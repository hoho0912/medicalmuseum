set -e
P=$PWD/out/palace_kan/.venv/bin/python; $P blender/arch_model_1903_seoul/palace_pack.py out/palace_kan/pack | tail -5
node scripts/pack_palace_kan.mjs out/palace_kan/pack out/candidates/palace_kan/palace_kan_raw.glb | tail -1
python3 - <<'Y'
import sys; sys.path.insert(0,'scripts'); from pathlib import Path; import optimize_non_context_glbs as O
T=Path('viewer/assets/textures'); m=O.preseed_existing_textures(T); b,_=O.externalize_textures_and_repack(Path('out/candidates/palace_kan/palace_kan_raw.glb').read_bytes(),T,m); Path('out/candidates/palace_kan/palace_kan_pack.glb').write_bytes(b); print(round(len(b)/1e6,2),'MB')
Y
for k in cgk_201:w380863266 cgk_205:w613371843; do node out/palace_kan/scan_hall.mjs out/candidates/scan0101/${k#*:}.glb out/candidates/palace_kan/${k%:*}.glb "$(cat out/palace_kan/scan/${k%:*}.json)" | tail -1; done
for k in cgk_201 cgk_205; do node out/palace_kan/scan2/clean.mjs out/candidates/palace_kan/$k.glb 2.6 2.2; done
R=out/palace_kan/root; cp out/candidates/palace_kan/palace_kan_pack.glb out/candidates/palace_kan/cgk_201.glb out/candidates/palace_kan/cgk_205.glb $R/viewer/assets/models/; cp viewer/js/app.js viewer/js/buildings.js $R/viewer/js/; cp viewer/data/buildings.json $R/viewer/data/; cp viewer/assets/models/manifest.json $R/viewer/assets/models/
python3 out/palace_kan/scan2/pre_drop.py
/usr/bin/python3 -B scripts/build_palace_kan_data.py out/palace_kan/pack/meta.json --root $PWD/$R

cd "$(git rev-parse --show-toplevel)"; out/palace_kan/.venv/bin/python out/palace_kan/scan2/apply.py
