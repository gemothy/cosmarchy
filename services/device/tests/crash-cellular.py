"""Disposable systemd harness. Simulate losing the LTE worker after activation."""
import os
from pathlib import Path
import runpy
import sys
from unittest.mock import Mock

root = Path(os.environ['RUNTIME_DIRECTORY'])
assert root.parent == Path('/run') and root.name.startswith('cosmo-crash-test-')
cell = runpy.run_path(str(Path(__file__).resolve().with_name('cellular.py')))
env = cell['session'].__globals__
fake = Mock()
fake.g = {'FSDATA':str(root)}
fake.m.PARAMS = root
fake.m.WWAN_AT = root/'port'
fake.m.nv_sums.return_value = dict(test='mock')
fake.idle_or_unloaded.side_effect = [False,True]
env.update(hw=fake, runtime=root, owner=root/'owner', lock_path=root/'lock',
           tags_link=root/'link', stats=root/'stats', run=Mock(return_value=Mock(returncode=3)))
if sys.argv[1] == 'start':
    (root/'data').mkdir()
    (root/'allow_net').write_text('1')
    fake.inspect_cards.side_effect=lambda *args: os._exit(42)
    cell['session'](fake.m.nv_sums(),False)
    raise AssertionError('worker unexpectedly returned')
elif sys.argv[1] == 'stop':
    assert os.environ['EXIT_STATUS']=='42'
    cell['recover']()
    fake.m.modem_off.assert_called_once()
    assert (root/'allow_net').read_text()=='0'
    assert not (root/'owner').exists()
    print('PASS systemd post-stop cleanup with simulated hardware')
else:
    raise ValueError()
