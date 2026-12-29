"""pc_client.py가 저장한 IQ(capture.cs16, capture.json)의 파형과 스펙트럼을 그림으로 저장한다.

  python plot_iq.py <capture 폴더> <그림 파일.png>

PC에서 쓴다(numpy, matplotlib 필요). 0 dBFS 기준은 2048(12비트 가정)이다.
"""
import json,sys
import numpy as np, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
d=sys.argv[1]; m=json.load(open(d+'/capture.json',encoding='utf-8'))
x=np.fromfile(d+'/capture.cs16','<i2').astype(float).reshape(-1,m['num_ch'],2)
z=(x[...,0]+1j*x[...,1])/2048.0
n=4096; w=np.hanning(n); f=np.fft.fftshift(np.fft.fftfreq(n,1/m['fs_hz']))/1e6
fig,ax=plt.subplots(2,1,figsize=(9,6.4),constrained_layout=True)
t=np.arange(64)/m['fs_hz']*1e6
ax[0].plot(t,z[:64,0].real,label='I'); ax[0].plot(t,z[:64,0].imag,label='Q')
ax[0].set(xlabel='Time (us)',ylabel='RX1 (full scale = 1)',title='RX1, first 64 samples'); ax[0].legend(loc='upper right'); ax[0].grid(alpha=.3)
for c in range(m['num_ch']):
    s=z[:len(z)//n*n,c].reshape(-1,n)*w; p=(abs(np.fft.fftshift(np.fft.fft(s,axis=1),axes=1))**2).mean(0)/w.sum()**2
    ax[1].plot(f,10*np.log10(p+1e-15),label='RX%d'%(c+1),lw=1); k=p.argmax(); print('RX%d peak %.4f MHz %.1f dBFS'%(c+1,f[k],10*np.log10(p[k])))
ax[1].set(xlabel='Offset from fc (MHz)',ylabel='dBFS',title='Spectrum, fs = %.2f MS/s, %d samples per channel'%(m['fs_hz']/1e6,len(z))); ax[1].legend(loc='upper right'); ax[1].grid(alpha=.3)
fig.savefig(sys.argv[2],dpi=120); print(m['blocks'],m['first_sample_gaps'],m['seq_errors'])
