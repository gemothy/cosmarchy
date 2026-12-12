"""Exercise full pinned application files against PTYs. Never opens the phone UART."""
from pathlib import Path
import hashlib
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_iap import rehearse
from check_stock import check, FILES

def verify(stock, candidate):
    check(stock,'V1.1.1.16','R1.1.1.14')
    data=candidate.read_bytes()
    if hashlib.sha256(data).hexdigest() not in ('b81600f0dd1633c771bcf657a1e1e2307f181ff0e97cfb9e5cbf69d3f0d2e48f',
                                         'd1af6c95f76e56c6491e2ad8cba93e1d8b9dc8a19891fec1d9ff2c650ba803d1'):
        raise ValueError('wrong candidate')
    for name,image in [('Cosmo_firmware-orbit.bin',data),(next(iter(FILES)),(stock/next(iter(FILES))).read_bytes())]:
        print(name,rehearse(name,image),'blocks matched',flush=True)

if __name__=='__main__':
    verify(Path(sys.argv[1]),Path(sys.argv[2]))
