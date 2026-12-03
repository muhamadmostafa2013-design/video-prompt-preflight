"""Offline encoded-media calibration. No VPP scores, speech or lip inference."""
import array
import hashlib
import json
import math
import pathlib
import statistics
import subprocess
import tempfile
import wave

FPS, RATE, SIDE = 50, 48000, 64
LIMITS = dict(median_abs_ms=60, p95_abs_ms=100, max_abs_ms=150, drift_ms=80)


def command(args):
    return subprocess.run(args, check=True, capture_output=True, timeout=90).stdout


def run_case(root, name, duration, visual, audio, expected):
    raw = root / 'video.gray'
    wav = root / 'audio.wav'
    video = root / (name + '.mp4')
    white = {i for t in visual for i in range(round(t * FPS / 1000), round(t * FPS / 1000) + 5)}
    with raw.open('wb') as f:
        for i in range(duration * FPS):
            f.write(bytes([255 if i in white else 0]) * SIDE * SIDE)
    data = array.array('h', [0]) * (RATE * duration)
    pulse = array.array('h', (int(10000 * math.sin(2 * math.pi * 1000 * i / RATE)) for i in range(RATE // 10)))
    for t in audio:
        s = round(t * RATE / 1000)
        data[s:s + len(pulse)] = pulse
    with wave.open(str(wav), 'wb') as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(RATE)
        f.writeframes(data.tobytes())
    command(['ffmpeg','-v','error','-y','-f','rawvideo','-pixel_format','gray','-video_size',f'{SIDE}x{SIDE}','-framerate',str(FPS),'-i',str(raw),'-i',str(wav),'-c:v','libx264','-threads','1','-pix_fmt','yuv420p','-c:a','aac','-b:a','128k',str(video)])
    meta = json.loads(command(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(video)]))
    v = command(['ffmpeg','-v','error','-i',str(video),'-map','0:v:0','-vf','scale=1:1,format=gray','-f','rawvideo','-'])
    a = array.array('h')
    a.frombytes(command(['ffmpeg','-v','error','-i',str(video),'-map','0:a:0','-ac','1','-ar',str(RATE),'-f','s16le','-']))
    vis = [round(i * 1000 / FPS, 3) for i,x in enumerate(v) if x>128 and (i==0 or v[i-1]<=128)]
    # Detect energy in nonoverlapping 5-ms windows, requiring 10 ms sustained energy.
    window = RATE // 200
    active = [max(abs(x) for x in a[i:i+window]) > 1500 for i in range(0,len(a),window)]
    aud = [i*5 for i in range(len(active)-1) if active[i] and active[i+1] and (i==0 or not active[i-1])]
    offsets = [y-x for x,y in zip(vis,aud)]
    metrics = None
    if len(vis)!=len(visual) or len(aud)!=len(audio):
        decision='REVIEW'
    elif not aud:
        decision='FAIL_AUDIO'
    elif len(vis)!=len(aud) or len(vis)<6:
        decision='REVIEW'
    else:
        errors=sorted(map(abs,offsets))
        metrics=dict(median_abs_ms=statistics.median(errors),p95_abs_ms=errors[math.ceil(.95*len(errors))-1],max_abs_ms=max(errors),drift_ms=abs(statistics.median(offsets[-2:])-statistics.median(offsets[:2])))
        decision='FAIL_SYNC' if any(metrics[k]>LIMITS[k] for k in LIMITS) else 'PASS'
    # Compare detected landmarks to the generator's known ground truth independently.
    max_detection_error = max([abs(x-y) for x,y in zip(vis,visual)]+[abs(x-y) for x,y in zip(aud,audio)]+[0])
    accepted = decision==expected and len(vis)==len(visual) and len(aud)==len(audio) and max_detection_error<=20
    return dict(case=name,expected=expected,observed=decision,calibration_accepted=accepted,duration_seconds=float(meta['format']['duration']),media_sha256=hashlib.sha256(video.read_bytes()).hexdigest(),video_marks_ms=vis,audio_marks_ms=aud,signed_offsets_ms=offsets,metrics=metrics,max_landmark_detection_error_ms=max_detection_error)


def main():
    short=[1000,2000,4000,5000,7000,8000]
    long=[5000,15000,25000,35000,45000,55000]
    cases=[('aligned',9,short,short,'PASS'),('audio_leads_200ms',9,short,[x-200 for x in short],'FAIL_SYNC'),('audio_lags_200ms',9,short,[x+200 for x in short],'FAIL_SYNC'),('drift_0_300ms',60,long,[x+i*60 for i,x in enumerate(long)],'FAIL_SYNC'),('silent_audio',9,short,[],'FAIL_AUDIO'),('visual_cue_lags_260ms',9,[x+260 for x in short],short,'FAIL_SYNC')]
    with tempfile.TemporaryDirectory(prefix='vpp-sync-calibration-') as d:
        rows=[run_case(pathlib.Path(d),*case) for case in cases]
    result=dict(scope='synthetic encoded flash and tone calibration only; not real speech, lip sync or VPP output',ffmpeg_version=command(['ffmpeg','-version']).decode().splitlines()[0],thresholds=LIMITS,total=len(rows),accepted=sum(r['calibration_accepted'] for r in rows),cases=rows)
    print(json.dumps(result,indent=2,allow_nan=False))
    return 0 if result['accepted']==result['total'] else 1


if __name__=='__main__':
    raise SystemExit(main())
