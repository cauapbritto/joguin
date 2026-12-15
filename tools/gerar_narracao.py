"""Gera as falas da IARA no tênis (assets/sounds/narracao/): a entrada em quadra e o vencedor.

As frases e os nomes estão em soulstrike/tenis_narracao.py (LINES e um nome por personagem). Para
cada fala a ferramenta:

1. lê o texto com o Chatterbox Multilingual pt-BR (ResembleAI/Chatterbox-Multilingual-pt-br, licença
   MIT), com a voz-base "Dora" do Kokoro (licença Apache) e a emoção alta de locutora;
2. gera algumas tomadas e escolhe a melhor ouvindo de volta com o Whisper (faster-whisper): a que
   fala as palavras certas, sem sobra no fim;
3. aplica o tratamento de "voz forte": 2 semitons mais grave (formantes preservados), graves e
   presença, compressor, um brilho digital leve (ela é uma IA), os ecos do alto-falante do estádio e
   uma cauda de estádio em estéreo. "abafado" = o alto-falante do corredor ouvido do vestiário;
4. grava <id>.ogg e o narracao.json com a duração de cada fala (o jogo usa para a fila andar).

Toda saída do Chatterbox leva a marca d'água inaudível da fabricante (Perth). O jogo não precisa de
nada disto: ele só toca os .ogg.

Preparo (só no computador que gera; uns 4 GB):
    python -m venv /tmp/tts/venv
    /tmp/tts/venv/bin/pip install "chatterbox-tts @ git+https://github.com/resemble-ai/chatterbox" \\
        kokoro-onnx faster-whisper soundfile
    # Chatterbox: ve.pt, conds.pt, Cangjie5_TC.json de ResembleAI/chatterbox; t3_pt_br.safetensors,
    #   grapheme_mtl_merged_expanded_v1.json e s3gen_v3.pt (gravado como s3gen.pt) de
    #   ResembleAI/Chatterbox-Multilingual-pt-br, todos na mesma pasta (--chatterbox)
    # Kokoro: kokoro-v1.0.onnx e voices-v1.0.bin (github.com/thewh1teagle/kokoro-onnx, model-files-v1.0)
    # Whisper: Systran/faster-whisper-small (pasta com model.bin etc., ou só "small")
    # e o ffmpeg com rubberband e libvorbis

Uso:
    /tmp/tts/venv/bin/python tools/gerar_narracao.py --chatterbox /tmp/tts/ckpt_v3 --kokoro /tmp/tts/kokoro \\
        --whisper /tmp/tts/whisper-small            # tudo (uns 30 min no processador)
    ... --falas bemvindos,nome_velocista --tomadas 5     # só algumas, com mais tomadas
    ... --tomada nome_geada=2                          # escolhe a tomada na mão
    ... --so-tratar                                    # refaz só o tratamento (usa as tomadas guardadas)
"""
import argparse
import difflib
import json
import subprocess
import sys
import unicodedata
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
import soundfile as sf  # noqa: E402

from soulstrike import tenis_narracao as TN  # noqa: E402

SR = 44100
OUT = TN.DIR
VOICE_REF = ("Atenção, jogadores! Aqui é a IARA, juíza do Soul Strike Open. "
             "A quadra central está lotada hoje, e a partida promete. Preparem as raquetes, que o jogo vai começar!")
SEMITONES = -2.0
CFG = 0.3
TRIM = ("silenceremove=start_periods=1:start_threshold=-42dB,areverse,"
        "silenceremove=start_periods=1:start_threshold=-42dB,areverse")


# ── utilidades de som ────────────────────────────────────────────────
def ff(src, filt, sr=SR):
    """Arquivo -> mono float32 em `sr`, passando pelos filtros do ffmpeg."""
    out = subprocess.run(["ffmpeg", "-v", "error", "-i", str(src), "-af", filt, "-ac", "1", "-ar", str(sr),
                          "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(out, np.float32).copy()


def lowpass(x, hz, order=2):
    from scipy.signal import butter, sosfilt
    return sosfilt(butter(order, hz, fs=SR, output="sos"), x).astype(np.float32)


def bandpass(x, lo, hi):
    from scipy.signal import butter, sosfilt
    return sosfilt(butter(2, (lo, hi), btype="band", fs=SR, output="sos"), x).astype(np.float32)


def fftconv(a, b):
    n = len(a) + len(b) - 1
    size = 1 << (n - 1).bit_length()
    return np.fft.irfft(np.fft.rfft(a, size) * np.fft.rfft(b, size), size)[:n].astype(np.float32)


def room(seed, seconds, decay, bright):
    """Resposta de sala sintética: ruído que morre aos poucos (a cauda do estádio)."""
    n = int(seconds * SR)
    t = np.arange(n) / SR
    r = np.random.default_rng(seed).standard_normal(n) * np.exp(-t / decay)
    r[: int(0.02 * SR)] = 0
    r = lowpass(r, bright)
    return (r / np.sqrt((r ** 2).sum())).astype(np.float32)


def strong_voice(path, semitones=SEMITONES):
    """A voz seca já forte: mais grave, encorpada, comprimida e com o brilho digital da IA."""
    p = 2 ** (semitones / 12)
    dry = ff(path, f"{TRIM},rubberband=pitch={p:.4f}:formant=preserved,highpass=f=90,"
                   "equalizer=f=170:t=q:w=1:g=4,equalizer=f=3000:t=q:w=1.2:g=3,"
                   "acompressor=threshold=0.08:ratio=4:attack=5:release=150:makeup=2.5")
    shine = ff(path, f"{TRIM},rubberband=pitch={p * 2:.4f}:formant=preserved,highpass=f=2200")
    n = min(len(dry), len(shine))
    v = dry[:n] + 0.06 * shine[:n]
    return v / (np.abs(v).max() + 1e-9) * 0.9


def speaker(v, kind):
    """O alto-falante: ecos curtos e a cauda do lugar, em estéreo (L e R com caudas diferentes)."""
    if kind == "abafado":                                   # o corredor, do outro lado da parede
        v = bandpass(v, 250, 2600) * 0.8
        echoes, tail, wet = ((0.07, 0.25),), (1.3, 0.25, 3000), 0.5
    else:
        echoes, tail, wet = ((0.11, 0.25), (0.24, 0.12)), (2.2, 0.42, 4000), 0.42
    out = np.zeros(len(v) + int((tail[0] + 0.4) * SR), np.float32)
    out[: len(v)] += v
    for delay, gain in echoes:
        d = int(delay * SR)
        e = lowpass(v, 3500) * gain
        out[d: d + len(e)] += e
    left, right = out.copy(), out.copy()
    for ch, seed in ((left, 1), (right, 2)):
        w = fftconv(v, room(seed, *tail))
        ch[: len(w)] += wet * w[: len(ch)]
    st = np.stack([left, right], 1)
    st /= np.abs(st).max() + 1e-9
    st *= 0.89
    loud = np.abs(st).max(1)                               # corta o fim da cauda quando já não se ouve
    keep = np.nonzero(loud > 10 ** (-55 / 20))[0]
    end = min(len(st), (keep[-1] + 1) if len(keep) else len(st))
    st = st[:end]
    fade = min(len(st), int(0.08 * SR))
    st[-fade:] *= np.linspace(1, 0, fade)[:, None]
    return st


def encode_ogg(st, path):
    raw = path.with_suffix(".f32")
    st.astype(np.float32).tofile(raw)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", str(raw),
                    "-c:a", "libvorbis", "-q:a", "4", str(path)], check=True)
    raw.unlink()


# ── a voz ────────────────────────────────────────────────────────────
def make_reference(kokoro_dir, cache):
    path = cache / "voz_base.wav"
    if not path.is_file():
        from kokoro_onnx import Kokoro
        k = Kokoro(str(kokoro_dir / "kokoro-v1.0.onnx"), str(kokoro_dir / "voices-v1.0.bin"))
        samples, sr = k.create(VOICE_REF, voice="pf_dora", speed=1.0, lang="pt-br")
        sf.write(path, samples, sr)
    return path


def load_chatterbox(ckpt):
    import torch
    torch.set_num_threads(max(1, torch.get_num_threads()))
    from chatterbox.models.s3gen import S3Gen
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS
    original = S3Gen.load_state_dict

    def lenient(self, state, strict=True, **kw):   # o s3gen_v3 não traz 2 tabelas que o modelo calcula sozinho
        return original(self, state, strict=False, **kw)
    S3Gen.load_state_dict = lenient
    return ChatterboxMultilingualTTS.from_local(ckpt, "cpu", t3_model="t3_pt_br.safetensors")


def take_path(cache, clip_id, take):
    return cache / "tomadas" / f"{clip_id}_t{take}.wav"


def generate(model, ref, clip_id, text, emotion, takes, cache):
    import torch
    for take in range(takes):
        path = take_path(cache, clip_id, take)
        if path.is_file():
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        torch.manual_seed(zlib.crc32(f"{clip_id}:{take}".encode()))
        wav = model.generate(text, language_id="pt", audio_prompt_path=str(ref), exaggeration=emotion,
                             cfg_weight=CFG)
        sf.write(path, wav.squeeze(0).numpy(), model.sr)
        print(f"  {clip_id} tomada {take}: {wav.shape[-1] / model.sr:.2f} s", flush=True)


# ── escolher a tomada ────────────────────────────────────────────────
def plain(text):
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    return " ".join("".join(c if c.isalnum() else " " for c in text).split())


def speech_seconds(path):
    return len(ff(path, TRIM, 16000)) / 16000


def pick(whisper, clip_id, targets, takes, cache, prompt):
    """A melhor tomada: a que o Whisper entende mais parecida com o texto (lido ou da legenda). Entre as
    de nota mais alta, a de duração do meio: nem a cortada nem a que sobra no fim."""
    import librosa
    heard_takes = []
    for take in range(takes):
        path = take_path(cache, clip_id, take)
        if not path.is_file():
            continue
        audio = librosa.load(str(path), sr=16000)[0]
        segs, _ = whisper.transcribe(audio, language="pt", beam_size=5, initial_prompt=prompt)
        heard = " ".join(s.text.strip() for s in segs)
        score = max(difflib.SequenceMatcher(None, plain(heard), plain(t)).ratio() for t in targets)
        secs = speech_seconds(path)
        expected = 0.35 + 0.075 * len(targets[0])
        if secs > expected * 2.2:                           # sobrou som no fim (o modelo inventou)
            score -= 0.3
        print(f"  {clip_id} t{take}: {score:.2f} {secs:.2f}s ouviu: {heard}", flush=True)
        heard_takes.append((round(score, 2), secs, take, heard))
    if not heard_takes:
        return None
    top = max(t[0] for t in heard_takes)
    tied = sorted((t for t in heard_takes if t[0] >= top - 0.05), key=lambda t: t[1])
    score, _secs, take, heard = tied[(len(tied) - 1) // 2]
    return score, take, heard


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--chatterbox", type=Path, help="pasta com os arquivos do Chatterbox pt-BR")
    ap.add_argument("--kokoro", type=Path, help="pasta com kokoro-v1.0.onnx e voices-v1.0.bin")
    ap.add_argument("--whisper", default="small", help="pasta do faster-whisper (ou o nome do modelo)")
    ap.add_argument("--cache", type=Path, default=Path("/tmp/narracao"), help="tomadas e escolhas")
    ap.add_argument("--falas", help="ids separados por vírgula (padrão: todas)")
    ap.add_argument("--tomadas", type=int, default=3)
    ap.add_argument("--tomada", action="append", default=[], help="id=n: usa essa tomada")
    ap.add_argument("--so-escolher", action="store_true", help="não gera: escolhe de novo e refaz o tratamento")
    ap.add_argument("--so-tratar", action="store_true", help="não gera nem escolhe: refaz só o tratamento")
    args = ap.parse_args()

    lines = TN.all_lines()
    ids = args.falas.split(",") if args.falas else list(lines)
    unknown = [i for i in ids if i not in lines]
    if unknown:
        ap.error(f"falas desconhecidas: {unknown}")
    args.cache.mkdir(parents=True, exist_ok=True)
    picks_path = args.cache / "escolhas.json"
    picks = json.loads(picks_path.read_text()) if picks_path.is_file() else {}

    if not args.so_tratar and not args.so_escolher:
        ref = make_reference(args.kokoro, args.cache)
        model = load_chatterbox(args.chatterbox)
        for clip_id in ids:
            text, _caption, _kind, emotion = lines[clip_id]
            generate(model, ref, clip_id, text, emotion, args.tomadas, args.cache)
        del model
    if not args.so_tratar:
        from faster_whisper import WhisperModel
        whisper = WhisperModel(args.whisper, device="cpu", compute_type="int8")
        names = ", ".join(c[1].rstrip("!").title() for k, c in lines.items() if k.startswith("nome_"))
        prompt = f"Soul Strike Open. Personagens: {names}."
        for clip_id in ids:
            best = pick(whisper, clip_id, (lines[clip_id][1], lines[clip_id][0]), args.tomadas, args.cache, prompt)
            if best is not None:
                picks[clip_id] = {"tomada": best[1], "nota": best[0], "ouviu": best[2]}
    for item in args.tomada:
        clip_id, n = item.split("=")
        picks.setdefault(clip_id, {})["tomada"] = int(n)
    picks_path.write_text(json.dumps(picks, ensure_ascii=False, indent=1))

    OUT.mkdir(parents=True, exist_ok=True)
    manifest_path = OUT / "narracao.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.is_file() else {}
    manifest["voz"] = "IARA: Chatterbox Multilingual pt-BR (MIT), voz-base Kokoro pf_dora (Apache-2.0)"
    clips = manifest.setdefault("clips", {})
    for clip_id in ids:
        if clip_id not in picks:
            print(f"  {clip_id}: sem tomada", flush=True)
            continue
        _text, caption, kind, _emotion = lines[clip_id]
        v = strong_voice(take_path(args.cache, clip_id, picks[clip_id]["tomada"]))
        encode_ogg(speaker(v, kind), OUT / f"{clip_id}.ogg")
        clips[clip_id] = {"file": f"{clip_id}.ogg", "dur": round(len(v) / SR, 3), "texto": caption}
        print(f"{clip_id}: {len(v) / SR:.2f} s ({kind})", flush=True)
    manifest["clips"] = dict(sorted(clips.items()))
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
