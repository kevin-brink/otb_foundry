"""Illustrative latency budgets, NOT device measurements. Standard library only."""
import random, statistics
R=random.Random(20261125); N=100000

def report(name, f):
    x=sorted(f() for _ in range(N))
    print(f'{name:36} median {statistics.median(x):5.1f} ms | p95 {x[int(.95*N)-1]:5.1f} ms')

for rate in (60,120):
    frame=1000/rate
    for transport,lo,hi in [('USB example',1,8),('wireless example',4,16)]:
        # Transport, scheduling, game-frame wait, render/queue and display scanout.
        # Display processing is assumed 5–15 ms; actual TV and game vary.
        def game(): return R.uniform(lo,hi)+R.uniform(0,2)+R.uniform(0,frame)+R.uniform(frame,2*frame)+R.uniform(0,frame)+R.uniform(5,15)
        report(f'Game {rate} Hz {transport}',game)
    # Input delivery + 8 ms polling + UI dispatch + frame wait + scanout + TV processing.
    report(f'Foundry menu {rate} Hz wireless',lambda: R.uniform(4,16)+R.uniform(0,8)+R.uniform(0,3)+R.uniform(0,frame)+R.uniform(0,frame)+R.uniform(5,15))
# Window activation adds a separate hypothetical compositor delay; failed activation excluded.
report('Command Link 60 Hz wireless',lambda: R.uniform(4,16)+R.uniform(0,8)+R.uniform(0,3)+R.uniform(0,100)+R.uniform(0,1000/60)+R.uniform(0,1000/60)+R.uniform(5,15))
print('Foundry does not forward game input. Modeled serial overhead to games: 0 ms; CPU/GPU contention not modeled.')
