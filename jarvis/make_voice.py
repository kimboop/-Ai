"""자연스러운 'Yes, sir' 음성 파일(yes_sir.wav)을 만든다.

Microsoft의 신경망(Neural) 음성을 써서 사람 목소리처럼 들린다. 인터넷 연결 필요.
yes_sir.wav 가 생기면 hey_jarvis.py 는 다음 대답부터 자동으로 이 파일을 쓴다
(켜 둔 자비스를 다시 시작할 필요 없음).

사용법:
    python make_voice.py                          # 기본: 영국 남성(집사 느낌)
    python make_voice.py --voice en-US-GuyNeural  # 다른 목소리
    python make_voice.py --text "At your service, sir."
    python make_voice.py --samples                # 추천 목소리 여러 개 들어 보기
"""
import argparse
import asyncio
import os
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "yes_sir.wav")

# 자비스(영화 속 영국 AI 집사)에 어울리는 순서로 추천
VOICES = {
    "en-GB-RyanNeural": "영국 남성, 차분한 집사 느낌 (기본)",
    "en-GB-ThomasNeural": "영국 남성, 조금 더 낮고 무게감",
    "en-US-GuyNeural": "미국 남성, 또렷하고 친근함",
    "en-US-ChristopherNeural": "미국 남성, 낮고 진지함",
    "en-GB-SoniaNeural": "영국 여성, 차분함",
}


async def synth(text, voice, rate, mp3_path):
    import edge_tts
    await edge_tts.Communicate(text, voice, rate=rate).save(mp3_path)


def make_wav(text, voice, rate, out_path):
    import soundfile as sf
    fd, mp3 = tempfile.mkstemp(suffix=".mp3")
    os.close(fd)
    try:
        asyncio.run(synth(text, voice, rate, mp3))
        data, sr = sf.read(mp3, dtype="float32")
        sf.write(out_path, data, sr)
    finally:
        os.remove(mp3)
    return out_path


def play(path):
    try:
        import sounddevice as sd
        import soundfile as sf
        data, sr = sf.read(path, dtype="float32")
        sd.play(data, sr)
        sd.wait()
    except Exception as e:
        print(f"(재생 실패: {e})")


def main():
    p = argparse.ArgumentParser(description="자연스러운 Yes, sir 음성 만들기")
    p.add_argument("--voice", default="en-GB-RyanNeural", help="목소리 이름 (--samples 로 들어 보기)")
    p.add_argument("--text", default="Yes, sir.", help="대답할 문장")
    p.add_argument("--rate", default="-5%", help="말 빠르기 (예: -10%%, +0%%)")
    p.add_argument("--samples", action="store_true", help="추천 목소리를 차례로 들려주고 고르기")
    args = p.parse_args()

    if args.samples:
        names = list(VOICES)
        tmp = os.path.join(tempfile.gettempdir(), "jarvis_sample.wav")
        for i, name in enumerate(names, 1):
            print(f"{i}. {name} — {VOICES[name]}")
            make_wav(args.text, name, args.rate, tmp)
            play(tmp)
        choice = input("\n마음에 드는 번호를 입력하고 Enter (그냥 Enter = 1번): ").strip() or "1"
        args.voice = names[int(choice) - 1]

    print(f"'{args.text}' 를 {args.voice} 목소리로 만드는 중...")
    make_wav(args.text, args.voice, args.rate, OUT)
    print(f"완료: {OUT}")
    print("들려 드릴게요...")
    play(OUT)
    print("이제 자비스가 이 목소리로 대답합니다. (기본 목소리로 돌리려면 yes_sir.wav 를 지우세요)")


if __name__ == "__main__":
    main()
