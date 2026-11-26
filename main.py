"""Run: uv run python main.py --mode baseline --scene generated_track"""
import argparse
import csv
import math
import signal
import time
from datetime import datetime
from pathlib import Path
from sim_protocol import DonkeyClient
from driving import Controller, extract_observation, finite_number
from clef_advisor import ClefAdvisor
from laya_advisor import LayaAdvisor

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=9091)
    parser.add_argument('--scene', default='generated_track')
    parser.add_argument('--mode', choices=['baseline','laya','clef'], default='baseline')
    parser.add_argument('--source', choices=['vision','cte'], default='vision')
    parser.add_argument('--duration', type=float, default=120)
    parser.add_argument('--hz', type=float, default=20)
    parser.add_argument('--log-dir', default='results')
    args = parser.parse_args()
    if not math.isfinite(args.hz) or args.hz <= 0:
        parser.error("--hz must be finite and positive")
    client = DonkeyClient(args.host, args.port, args.scene)
    advisor = {'baseline': lambda: None, 'laya': LayaAdvisor, 'clef': ClefAdvisor}[args.mode]()
    prefix = 'clef' if args.mode == 'clef' else 'laya'
    controller = Controller()
    shutdown = False
    def on_stop(*_):
        nonlocal shutdown
        shutdown = True
    signal.signal(signal.SIGINT, on_stop)
    Path(args.log_dir).mkdir(parents=True, exist_ok=True)
    path = Path(args.log_dir) / f'{args.mode}_{datetime.now():%Y%m%d_%H%M%S}.csv'
    fields = ['time','sequence','speed','road_error','coverage','cte','hit','steering','throttle','brake','status','advice','risk',f'{prefix}_latency',f'{prefix}_error','steering_choice','steering_confidence','episode_start','active_node']
    print(f'Connecting to simulator at {args.host}:{args.port}; scene={args.scene}')
    print('Press Ctrl+C to stop. Logs:', path)
    client.start()
    if advisor:
        advisor.start()
    start = time.monotonic()
    last_seq = -1
    last_submitted = 0
    last_control = start
    previous_frame_at = None
    previous_position = None
    episode_start = 0
    next_control = start
    rows = 0
    try:
        with path.open('w', newline='', encoding='utf8') as f:
            writer = csv.DictWriter(f, fields)
            writer.writeheader()
            while not shutdown and time.monotonic() - start < args.duration:
                now = time.monotonic()
                if client.error and not client.ready and now - start > 3:
                    raise RuntimeError(client.error)
                if now < next_control:
                    time.sleep(min(.01, next_control - now))
                    continue
                seq, received_at, msg = client.snapshot()
                if not client.ready or msg is None:
                    time.sleep(.1)
                    continue
                if now - received_at > .75:
                    client.send_control(0, 0, .8)
                    time.sleep(.05)
                    continue
                if seq == last_seq:
                    time.sleep(.01)
                    continue
                next_control = max(next_control + 1 / args.hz, now)
                position = tuple(finite_number(msg.get(k), math.nan) for k in ('pos_x','pos_z'))
                if previous_position is not None:
                    elapsed = received_at - previous_frame_at
                    jump = math.dist(position, previous_position)
                    if elapsed > .75 or jump > 2 + 5 * max(0, elapsed):
                        controller.reset()
                        episode_start = seq
                previous_frame_at = received_at
                previous_position = position
                last_seq = seq
                obs, _ = extract_observation(msg, source=args.source)
                if obs.hit:
                    episode_start = seq + 1
                if advisor and now - last_submitted > 0.25:
                    state = {'speed':obs.speed, 'lane_error':obs.error, 'road_coverage':obs.coverage,
                             'cte':obs.cte if args.source == 'cte' else None,
                             'collision': bool(obs.hit), 'sensor': args.source,
                             'baseline_steering_rule': 'positive lane error -> positive steering',
                             'purpose': 'Simulated driving, small bounded corrections only'}
                    advisor.submit(seq, state)
                    last_submitted = now
                advice = advisor.get(seq) if advisor else None
                if advice and advice.sequence < episode_start:
                    advice = None
                dt = max(.02, min(now - last_control, .2))
                last_control = now
                steering, throttle, brake, status = controller.act(obs, advice, dt)
                client.send_control(steering, throttle, brake)
                writer.writerow({'time':round(now-start,3),'sequence':seq,'speed':obs.speed,
                                 'episode_start':episode_start,'active_node':msg.get('activeNode'),'road_error':obs.error,'coverage':round(obs.coverage,3),
                                 'cte':obs.cte,'hit':obs.hit,'steering':steering,
                                 'throttle':throttle,'brake':brake,'status':status,
                                 'advice':advice.choice if advice else '',
                                 'risk':advice.risk if advice else '',
                                 f'{prefix}_latency':advisor.last_latency if advisor else '',
                                 f'{prefix}_error':advisor.error if advisor else '',
                                 'steering_choice':getattr(advice, 'steering_choice', ''),
                                 'steering_confidence':getattr(advice, 'confidence', '')})
                rows += 1
                if rows % 40 == 0:
                    print(f'{now-start:5.1f}s speed={obs.speed:4.1f} error={str(obs.error):>7} '
                          f'steer={steering:+.2f} throttle={throttle:.2f} '
                          f'{args.mode}={getattr(advice, "steering_choice", "-")}/{advice.choice if advice else "-"} status={status}')
                if rows % 20 == 0:
                    f.flush()
    finally:
        try:
            client.close()
        finally:
            if advisor:
                advisor.close()
    print(f'Finished: {rows} telemetry frames recorded in {path}')

if __name__ == '__main__':
    main()
