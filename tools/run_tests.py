import sys,unittest,json
from pathlib import Path
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root))
(root/'audit').mkdir(exist_ok=True)
(root/'qa').mkdir(exist_ok=True)
suite=unittest.defaultTestLoader.discover(str(root/'tests'),top_level_dir=str(root))
with (root/'audit'/'testes.log').open('w',encoding='utf-8') as stream:result=unittest.TextTestRunner(stream=stream,verbosity=2).run(suite)
summary={'tests':result.testsRun,'passed':result.wasSuccessful(),'failures':len(result.failures),'errors':len(result.errors),'skipped':len(result.skipped)}
(root/'audit'/'validacao-testes.json').write_text(json.dumps(summary,indent=2),encoding='utf-8');print(json.dumps(summary));sys.exit(0 if result.wasSuccessful() else 1)
