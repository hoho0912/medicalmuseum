# 실측 5동 → 문 3채 → 행각 묶음 → 확인용 사본 (실물 뷰어는 고치지 않는다)
set -e; P=$PWD/out/palace_kan/.venv/bin/python
bash out/palace_kan/scan2/run.sh > /tmp/all_run.txt 2>&1
$P out/palace_kan/scan2/gates.py > /tmp/all_g.txt; node scripts/pack_palace_kan.mjs out/palace_kan/scan2/gates out/palace_kan/scan2/gates/roofs.glb >> /tmp/all_g.txt; node out/palace_kan/scan2/gates.mjs >> /tmp/all_g.txt
bash out/palace_kan/refresh.sh > /tmp/all_r.txt 2>&1; grep "넣은" /tmp/all_r.txt; python3 scripts/anchor_lock.py viewer out/palace_kan/root/viewer | tail -4
