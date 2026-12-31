"""Actual local playback of synthetic silent fixtures. No third-party content."""
import os,subprocess
from decoders import start_player
from test_next import wav_fixture
os.environ["SDL_AUDIODRIVER"]="dummy"
os.environ["SDL_VIDEODRIVER"]="dummy"
wav=wav_fixture()
video=subprocess.run(["ffmpeg","-hide_banner","-loglevel","error","-f","lavfi","-i","color=c=teal:s=64x64:r=10:d=0.4","-an","-c:v","libvpx","-f","webm","pipe:1"],capture_output=True,check=True,timeout=15).stdout
for data,media in ((wav,"audio/wav"),(video,"video/webm")):
    p=start_player(data,media)
    try:p.communicate(data,timeout=20)
    except subprocess.TimeoutExpired:p.kill();p.communicate();raise
    assert p.returncode==0
    print("BROWSER_NEXT_MEDIA_OK",media,len(data))
