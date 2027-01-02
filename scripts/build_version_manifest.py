#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Verify archive data/GLB/preset integrity, compute dynamic counts from viewer/data,
update viewer/data/archive_version.json, and generate SHA-256 file manifest.
"""
import argparse
import datetime
import glob
import hashlib
import json
import os
import re
import subprocess
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VIEWER_DIR = os.path.join(BASE_DIR, "viewer")
DATA_DIR = os.path.join(VIEWER_DIR, "data")
MODELS_DIR = os.path.join(VIEWER_DIR, "assets", "models")
VERSION_JSON = os.path.join(DATA_DIR, "archive_version.json")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def collect_tracked_files(file_manifest_rel):
    rel_paths = []
    for root, dirs, files in os.walk(VIEWER_DIR):
        dirs[:] = sorted(d for d in dirs if d not in ("node_modules", ".DS_Store", "__pycache__"))
        for fn in sorted(files):
            if fn.startswith("."):
                continue
            full = os.path.join(root, fn)
            rel = os.path.relpath(full, BASE_DIR).replace("\\", "/")
            if rel in ("viewer/data/archive_version.json", f"viewer/{file_manifest_rel}"):
                continue
            if rel.startswith("viewer/data/archive_files_v"):
                continue
            rel_paths.append(rel)

    for folder, pattern in (("scripts", "*"), ("scripts/map_builders", "*.py"), ("blender", "*.py")):
        for full in sorted(glob.glob(os.path.join(BASE_DIR, folder, pattern))):
            if os.path.isfile(full) and not os.path.basename(full).startswith("."):
                rel_paths.append(os.path.relpath(full, BASE_DIR).replace("\\", "/"))

    entries = []
    total_bytes = 0
    for rel in sorted(set(rel_paths)):
        full = os.path.join(BASE_DIR, rel)
        sz = os.path.getsize(full)
        total_bytes += sz
        entries.append({
            "path": rel,
            "bytes": sz,
            "sha256": sha256_file(full),
        })
    return entries, total_bytes


def verify_integrity():
    with open(os.path.join(DATA_DIR, "buildings.json"), encoding="utf-8") as f:
        buildings = json.load(f)
    with open(os.path.join(DATA_DIR, "photo_presets.json"), encoding="utf-8") as f:
        presets = json.load(f)
    with open(os.path.join(DATA_DIR, "landmarks_3d.json"), encoding="utf-8") as f:
        landmarks = json.load(f)
    with open(os.path.join(MODELS_DIR, "manifest.json"), encoding="utf-8") as f:
        manifest = json.load(f)
    with open(os.path.join(DATA_DIR, "map_calibration_metrics.json"), encoding="utf-8") as f:
        map_metrics = json.load(f)
    exc_path = os.path.join(DATA_DIR, "excavation_zones.json")
    exc_count = 0
    if os.path.exists(exc_path):
        with open(exc_path, encoding="utf-8") as f:
            exc_doc = json.load(f)
        exc_count = len(exc_doc.get("zones", []))

    b_ids = {b["id"] for b in buildings}
    models = manifest.get("models", {})
    unknown_model_bids = sorted(set(models.keys()) - b_ids)
    if unknown_model_bids:
        raise ValueError(f"manifest.json references unknown building IDs: {unknown_model_bids}")

    ref_glbs = {"daehan_front_plaza.glb", "daehan_front_plaza_now.glb", "daehan_front_plaza_early.glb"}
    for bid, meta in models.items():
        rel_url = meta["url"].split("?")[0].lstrip("./")
        full_glb = os.path.join(VIEWER_DIR, rel_url)
        if not os.path.exists(full_glb):
            raise FileNotFoundError(f"Missing GLB for {bid}: {full_glb}")
        ref_glbs.add(os.path.basename(full_glb))

    disk_glbs = {os.path.basename(p) for p in glob.glob(os.path.join(MODELS_DIR, "*.glb"))}
    unused_glbs = sorted(disk_glbs - ref_glbs)
    if unused_glbs:
        raise ValueError(f"Unreferenced GLB files on disk: {unused_glbs}")

    for p in presets:
        full_photo = os.path.join(VIEWER_DIR, p["photoUrl"].split("?")[0])
        if not os.path.exists(full_photo):
            raise FileNotFoundError(f"Missing preset photo for {p['id']}: {full_photo}")

    lm_count = sum(len(g.get("points", {})) for g in landmarks.get("groups", []))

    ext_manifest_p = os.path.join(BASE_DIR, "sources", "external_maps", "manifest.json")
    ext_count = 54
    if os.path.exists(ext_manifest_p):
        with open(ext_manifest_p, encoding="utf-8") as f:
            ext_data = json.load(f)
        if isinstance(ext_data, dict) and "items" in ext_data:
            ext_count = len(ext_data["items"])
        elif isinstance(ext_data, list):
            ext_count = len(ext_data)

    return {
        "buildings": len(buildings),
        "buildingsList": buildings,
        "glbMappedBuildings": len(models),
        "uniqueGlbFiles": len(disk_glbs),
        "presets": len(presets),
        "landmarks3d": lm_count,
        "excavationZones": exc_count,
        "externalSources": ext_count,
        "mapMetrics": map_metrics,
    }


def main():
    ap = argparse.ArgumentParser(description="Build & verify archive_version.json and file hash manifest")
    # 기본값은 지금 판 번호다. 옛 번호를 글자로 두면 인자 없이 돌렸을 때 판이 되돌아간다(2026-12-15).
    with open(VERSION_JSON, encoding="utf-8") as f:
        _cur = json.load(f)["version"]
    ap.add_argument("--version", default=_cur, help="Semantic version string (e.g. 1.0.26)")
    ap.add_argument("--edition-kr", default=None, help="Korean edition title (e.g. 제1.0.26판)")
    ap.add_argument("--check-only", action="store_true", help="Verify integrity and existing file hashes without writing")
    args, _unknown = ap.parse_known_args()
    args.edition_kr = args.edition_kr or f"제{args.version}판"

    stats = verify_integrity()

    # 판 올림은 파일 목록과 판 번호만 묶는다. 내용 검사(시대·지붕 겹침)는 여기서 돌리지 않는다
    # (2026-12-12 사용자 말씀: 지적한 버그의 검사를 판 올림에 모아 두는 구조를 고칠 것). 새 검사를 여기에 붙이지 않는다.
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

    with open(VERSION_JSON, encoding="utf-8") as f:
        ver_doc = json.load(f)

    if args.check_only:
        manifest_rel = ver_doc["fileManifest"]
        manifest_full = os.path.join(VIEWER_DIR, manifest_rel)
        stale_manifests = [
            os.path.basename(p)
            for p in sorted(glob.glob(os.path.join(DATA_DIR, "archive_files_v*.json")))
            if os.path.abspath(p) != os.path.abspath(manifest_full)
        ]
        if stale_manifests:
            raise SystemExit(f"Stale unreferenced manifest files present: {stale_manifests}")
        with open(manifest_full, encoding="utf-8") as f:
            mf = json.load(f)
        mismatches = []
        for entry in mf["files"]:
            fp = os.path.join(BASE_DIR, entry["path"])
            if not os.path.exists(fp) or sha256_file(fp) != entry["sha256"]:
                mismatches.append(entry["path"])
        if mismatches:
            raise SystemExit(f"Hash mismatches ({len(mismatches)}): {mismatches}")
        print(json.dumps({"status": "OK", "checkedFiles": len(mf["files"]), "stats": {k: v for k, v in stats.items() if k not in ("mapMetrics", "buildingsList")}}, ensure_ascii=False))
        return

    version = args.version
    edition_kr = args.edition_kr
    edition_code = f"DAU-3D-v{version}"
    now_iso = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).replace(microsecond=0).isoformat()
    today_str = now_iso[:10]
    manifest_rel = f"data/archive_files_v{version}.json"
    manifest_full = os.path.join(VIEWER_DIR, manifest_rel)

    index_html_p = os.path.join(VIEWER_DIR, "index.html")
    with open(index_html_p, encoding="utf-8") as f:
        html_src = f.read()
    html_new = re.sub(
        r"<title>대한의원 연건동 3D 지형복원 · 카메라 사각 검증 워크스테이션 \([^)]+\)</title>",
        f"<title>대한의원 연건동 3D 지형복원 · 카메라 사각 검증 워크스테이션 ({edition_kr} · v{version})</title>",
        html_src,
    )
    html_new = re.sub(
        r'(<div class="brand-badge" id="brand-edition-badge">)사적 서울 대한의원 · 190[68]년~현재 · [^<]+(</div>)',
        rf"\1사적 서울 대한의원 · 1906년~현재 · {edition_kr}\2",
        html_new,
    )
    if f'id="brand-edition-badge">사적 서울 대한의원 · 1906년~현재 · {edition_kr}</div>' not in html_new:
        raise ValueError("Failed to update #brand-edition-badge in viewer/index.html")
    if 'id="hud-edition"' in html_new:
        raise ValueError("Deprecated #hud-edition still present in viewer/index.html")
    era_nums = sorted({e for b in stats["buildingsList"] for e in b.get("eras", [])})
    era_count = len(era_nums)
    html_new = re.sub(
        r"\d+개 시대 건물 [\d,]+동을 실제 땅 높이 위에 세우고, 옛 사진 \d+장을",
        f"{era_count}개 시대 건물 {stats['buildings']:,}동을 실제 땅 높이 위에 세우고, 옛 사진 {stats['presets']}장을",
        html_new,
    )
    html_new = re.sub(
        r'href="\./style\.css(?:\?v=[^"]+)?"',
        f'href="./style.css?v={version}"',
        html_new,
    )
    html_new = re.sub(
        r'src="\./js/app\.js(?:\?v=[^"]+)?"',
        f'src="./js/app.js?v={version}"',
        html_new,
    )
    html_new = re.sub(r'"\./intro/(intro\.(?:css|js))(?:\?v=[^"]+)?"', rf'"./intro/\1?v={version}"', html_new)
    if html_new != html_src:
        with open(index_html_p, "w", encoding="utf-8") as f:
            f.write(html_new)

    for old_mf in glob.glob(os.path.join(DATA_DIR, "archive_files_v*.json")):
        if os.path.abspath(old_mf) != os.path.abspath(manifest_full):
            os.remove(old_mf)

    files, total_bytes = collect_tracked_files(manifest_rel)
    mf_payload = {
        "editionCode": edition_code,
        "version": version,
        "generatedAt": now_iso,
        "scope": "viewer/ (excluding node_modules & archive_version/archive_files), scripts/*, blender/*.py",
        "fileCount": len(files),
        "totalBytes": total_bytes,
        "files": files,
    }
    with open(manifest_full, "w", encoding="utf-8") as f:
        json.dump(mf_payload, f, ensure_ascii=False, indent=2)
        f.write("\n")

    mm = stats["mapMetrics"]
    ver_doc["edition"] = f"{edition_kr} (Edition {version} · Build {today_str.replace('-', '.')})"
    ver_doc["version"] = version
    ver_doc["editionCode"] = edition_code
    ver_doc["releasedAt"] = now_iso
    # 시대 이름은 뷰어의 시대 단추에서 읽는다(여기에 따로 적어 두면 시대 구분을 바꿀 때 옛 이름이 남는다)
    era_labels = [f"{y.strip()} ({l.strip()})" for y, l in re.findall(
        r'<span class="era-year">([^<]+)</span>\s*<span class="era-label">([^<]+)</span>', html_new)]
    if len(era_labels) != era_count:
        raise SystemExit(f"시대 단추 {len(era_labels)}개와 시대 수 {era_count}개가 다릅니다.")
    ver_doc["summary"] = {
        "eras": era_count,
        "eraLabels": era_labels,
        "calibratedMaps": len(mm["layers"]),
        "mapMethods": mm["methodsSummary"],
        "mapGcpResidualRmsMetersRange": mm["gcpResidualRmsRangeM"],
        "mapCheckPointRmsMetersRange": mm.get("checkPointRmsRangeM"),
        "mapInteriorLooRmsMetersRange": mm["interiorLooRmsRangeM"],
        "totalBuildings3D": stats["buildings"],
        "blenderGlbModelsMapped": stats["glbMappedBuildings"],
        "uniqueBlenderGlbFiles": stats["uniqueGlbFiles"],
        "calibratedPhotoPresets": stats["presets"],
        "landmarks3dPoints": stats["landmarks3d"],
        "excavationSurveyZones": stats["excavationZones"],
        "externalVerifiedSources": stats["externalSources"],
    }

    default_highlights = {
        "1.0.68": [
            "이야기·기록의 상세 창 안에서 그림, 원문 글, 영상을 바로 봄: 받아 둔 원본을 이어 1,487건 가운데 1,202건이 창 안에서 보임. 상세 창의 폭을 보고서 창과 같게 맞춤",
            "그림을 누르면 화면에 맞춰 크게 뜨게 고침. 표기·인장의 전체 원판 44장에 큰 그림을 더하고, 글자가 읽히지 않던 지도 3장(DH-VIS-024·028·061)을 더 큰 원본으로 바꿈",
            "지도 설정 창을 「고른 시대에 쓰는 지도」와 「다른 시대의 지도」 목록 하나로 합침. 지도마다 무엇을 그린 지도인지와 바깥을 채운 지도를 글로 적고, 다른 시대의 지도를 깔면 알림과 되돌리기 단추가 나옴",
            "1910년 자료라도 조선총독부의원에 관한 12건을 1기에서 2기로 옮김(이야기·기록 9건, 표기·인장 2건, 보고서 1편)",
            "「처음 화면」 단추가 3D 뷰어, 인물 관계도, 연표, 일본 국회도서관 자료 안내에서 모두 첫 페이지로 감",
            "목록, 읽는 창의 종이색, 글자 크기, 시대 단추와 첫 페이지의 잘림과 가림을 고침",
        ],
        "1.0.67": [
            "첫 페이지 광역 모형을 1903년 「韓國京城全圖」 기준으로 새로 만듦: 지도에 인쇄된 등고선 사이를 비탈로 잇고 땅 높이는 부풀리지 않음. 집은 1912～13년 지적원도의 「垈」 필지에만 놓고 「田」 필지는 밭으로 그림. 밤 불빛은 전등과 등잔으로 나눔. 만드는 코드와 근거·추정은 blender/arch_model_1903_seoul/에 있음",
            "첫 페이지 병원 둘레 모형을 1:600 등고선 도면의 2척 간격 판 38장으로 다시 만들고, 광역과 근경을 바꾸는 단추, 건물로 바로 가는 이름표, 날씨 단추, 종로 전차를 더함",
            "영희전의 1916년 무렵 담·전각·땅을 복원함: 외벽과 내부 담장, 일첨문(추정), 수라간을 넣고 정전과 이안청을 팔작지붕으로 고침. 전사청 터의 건물을 1915년까지 전사청, 1916～1920년 전염병·지방병 연구과 연구실, 1921～1925년 제2간호부 기숙사로 나눔",
            "인물 관계도를 54명에서 131명으로 늘리고, 사람을 고르면 이어진 사람만 남게 바꿈. 이름 찾기, 시대로 좁히기, 뒤로 가기를 더하고 이름·생몰년·재직 기간을 원문대로 바로잡음",
            "지도 17종의 도로 표시를 지도마다 그려진 길만 남도록 다시 따고, 길의 폭 색 안내와 도로 진하기 막대를 더함. 0기 바깥 지도를 1903년 「韓國京城全圖」로 바꾸고 0～2기에서 1922년 추정 등고선을 뺌",
            "이야기·기록 1,431건 → 1,512건: 병원·학교·인물의 옛 사진 79건과 연구과 보고서의 근거 자료 2건. 상세 창의 닫기 단추가 창 밖으로 밀려 보이지 않던 것을 고침",
            "주제 연구 보고서 49편 → 50편: 「영희전 한옥에서 시작한 전염병·지방병 연구과」. 새 연구실의 완공(1920년 10월)과 사용 시작(1921년)을 나눠 바로잡음",
            "1911년 조산부·간호부 생도 엽서와 유리건판 7373을 영희전 어재실 앞에 정합하고, 엽서를 보낸 사토 쓰네키치의 이력을 더함",
            "지도 정합 기준에 맞춤점 목록 검사와 점을 고르는 규칙을 더하고, 작업 기록과 블렌더 원본을 main에 합칠 때 드라이브에 저절로 저장하게 함",
        ],
        "1.0.66": [
            "첫 페이지를 더함(viewer/intro/): 1908년 개원한 대한의원과 1909년에 지은 부속의학교를 4척 간격 등고선 판 19장 위에 놓은 건축모형. 보는 사람의 PC 시각에 따라 해의 방향과 창 불빛이 바뀌고, 연건동의 지금 날씨(Open-Meteo)에 따라 비·눈·안개·구름 그림자가 나타남. 길에는 사람과 인력거가 오가고 밤에는 초롱을 듦. 시대나 자료를 가리키는 주소(#…)로 들어오면 첫 페이지 없이 그 화면을 엶",
            "모형의 판 도면과 만드는 코드를 저장소에 둠(blender/arch_model_1908/)",
            "이야기·기록·보고서·인물 소개·건물·사진·지도·발굴조사·표기의 설명 글 전체를 전문 연구자용 문체로 고치고 원문과 어긋난 사실을 바로잡음(기준문서/설명글_작성기준.md). 검색에 이름 사전을 이어 다른 표기로도 같은 사람과 기관을 찾고, 이야기·기록을 분야 14개로 가려 볼 수 있음",
            "주제 연구 보고서 42편 → 49편, 이야기·기록 949건 → 991건: 마등산 부지 선정과 천주교 인물별 보고서, 서울 선교회보와 한국 천주교 사료, 외국어 자료의 한국어 번역, 일본 국회도서관 자료의 공개 등급 안내",
            "본관 양쪽 날개채를 설계도와 3차원 실측대로 고치고 병리연구실(1919년 설계도)과 동물실(1930년 도면)을 새로 넣음. 외래진료소를 1972년 항공사진과 배치도의 위치로 옮기고 연결 복도를 1931년 배치도대로 고침",
            "영희전의 외삼문·정전 일곽·일각문·수복청 일곽과 궁장을 사진과 발굴 자료에 맞춤. 병원 터의 땅을 1:600 등고선 도면 3매의 높이로 다시 만듦",
            "1913·1916년 지도와 창경궁·1922·1937·1946년 등의 지도를 다시 맞추고, 그 지도의 길과 건물 60여 동의 위치를 함께 고침",
        ],
        "1.0.65": [
            "한 사람의 소개를 인물 관계도와 3D 뷰어에서 한 가지로 보임: 이름·직함·사진·「누구인가」를 관계도 자료 한 곳에 두고 두 화면이 같은 함수(viewer/js/person_card.js)로 그림. 3D 뷰어에 인물 칸(주소 #person=)을 더해 그 사람에게 이어진 건물, 주제 연구 보고서, 이야기·기록과 원문을 보임",
            "인물 관계도의 사람 54명이 모두 3D 뷰어와 이어짐: 사람마다 자기 인물 자료(card)와 그 사람이 나오는 이야기·기록(mentions)을 적고, 단추를 「3D 지도에서 이어진 건물과 자료 보기」와 「인물 관계도에서 약력과 이어진 사람 보기」로 바꿈",
            "이야기·기록 77건을 더해 949건이 됨: 일본인 교수가 한국인 제자를 적은 기록 62건, 이탈리아 영사 카사티 5건, 영국 무관 보저 중령 10건. 원본 파일이 있는 21건은 「원본 받기」로 받음",
            "카사티가 대한의원에 입원한 날(1909년 11월 17일)과 보저 중령의 병명·병세·입원비 결정의 차례를 관계도와 두 주제 연구 보고서에 넣음",
            "인물 사진 48명: 보저 중령의 사진을 더하고, 사토 고조·시가 기요시·백인제·김종익의 사진을 원본 화소 그대로 다시 넣음. 이야기·기록 빌드가 관계도 사진을 지우지 않게 함",
        ],
        "1.0.64": [
            "첫 화면을 빨리 띄움: 자료와 모듈을 페이지가 열리자마자 한꺼번에 받고, 건물 모델은 화면을 띄운 뒤 받은 것부터 세움. 목록·검색·보고서는 모델을 기다리지 않고 쓸 수 있음",
            "주소 연동: 시대와 열어 둔 보고서·자료·표기·건물·옛 사진·발굴조사 1건을 주소의 # 뒤에 적고 그 주소로 같은 화면을 엶. 상세 창과 보고서 창의 「주소 복사」, 브라우저의 뒤로·앞으로 가기",
            "목록의 차례 고르기(기본·오래된 것부터·최근 것부터·이름 차례)와 「목록 받기 (CSV)」, 보고서 「인쇄·PDF」, 크게 띄운 그림의 원래 크기 보기, / 키로 검색 칸",
            "디자인 개편(디자인 모델 MagicPath Juice 1이 돌려준 안을 옮김): 테두리는 중립색 가는 선, 놋쇠색은 고른 것·근거 표시·원문 단추에만, 목록 탭과 보고서 탭은 밑줄 모양, 창 안 글자 11px 위, 보고서 본문 15px·한 줄 46자",
        ],
        "1.0.63": [
            "주제 연구 보고서에서 근거 번호를 누르면 보고서가 닫히던 것을 고침. 이제 보고서 옆(좁은 화면은 아래)에 그 자료가 펼쳐지고, 「지도에서 보기」로 나가면 상세 맨 위의 「보고서로 돌아가기」로 읽던 곳에 돌아옴. 자료 상세의 「소속 주제 보고서 전체 보기」는 「이 자료가 나오는 보고서 읽기」로 바꿈",
            "눌러서 여는 화면에 돌아가는 길이 없으면 실패하는 단위검사를 더함(scripts/test_viewer_logic.mjs)",
        ],
        "1.0.62": [
            "환자 사례 보고서 8편과 카사티 보고서의 근거 101건에 「원본 받기」 줄을 더함. 신문 전체 면·서울 선교회보·통감부문서와 실록의 글·논문 등 원본 111개를 구글 드라이브 「콘텐츠_원본」에 올리고 링크를 viewer/data/download_links.json에 적음. 원본 링크가 있는 자료 248건 → 349건",
        ],
        "1.0.61": [
            "대한의원 환자와 병원 사람들의 이야기 8건을 주제 연구 보고서로 더함(contents/reports/): 양기탁, 소네 통감의 병, 명동성당, 백동 수도원, 고종의 녹용, 창덕궁 콜레라, 남기창, 강석호. 보고서마다 자료에 적힌 것(팩트)과 자료를 견주어 짐작한 것(추론)을 나눔. 보고서 26편 → 34편",
            "이탈리아 영사 카사티 보고서에 1909년 서울 선교회보의 장례·마지막 성사·사위 롱동 가족 기록을 더함. 근거 15건 → 18건, 도판 11장 → 16장",
            "이야기·기록을 549건에서 641건으로 늘림. 보고서 근거 보충 묶음(contents/supplement_20261223/)은 17건에서 109건이 됨",
        ],
        "1.0.60": [
            "이탈리아 영사 카사티 주제 연구 보고서(contents/reports/casati.md)를 1909～1910년 황성신문·대한매일신보, 1902년 코리아 리뷰, 1906년판 영문 연감, 2018년 논문 2편, 양화진 안장자 명단으로 보완함. 「무슨 일이 있었는가」를 자료에 적힌 것(팩트)과 자료를 견주어 짐작한 것(추론)으로 나누고, 근거 15건과 도판 11장을 연결함",
            "우메 겐지로 용태 보고(도쿄대학 문서관 S0003/30/0087) 7면을 원본에서 다시 판독해 날짜·소변량·맥박 등 8곳을 고치고, 원문과 번역 전문·입원부터 사망까지의 보고서를 보완함",
            "이야기·기록을 532건에서 549건으로 늘림. 보고서 근거 보충 묶음(contents/supplement_20261223/) 17건을 더함",
        ],
        "1.0.59": [
            "주제 연구 보고서를 조사 묶음별 13편에서 주제별 26편으로 다시 씀(contents/reports/). 이름이나 낱말을 검색하면 자료 목록보다 먼저 그 사람·사건이 왜 나오는지 답이 보임. 작성 기준은 기준문서/주제연구보고서_작성기준.md, 검사는 scripts/topic_report.py",
            "이야기·기록과 표기·인장 글에서 조사 초안과 견주던 문장과 작업용 표현을 고침. 같은 표현이 다시 들어오면 빌드와 단위검사가 멈춤(scripts/reader_text.py)",
            "이야기·기록 532건 가운데 원본을 저장해 둔 247건의 파일 300개를 구글 드라이브 「콘텐츠_원본」에 올리고, 자료 상세 창에 「원본 받기」 줄을 더함(viewer/data/download_links.json의 contents 칸, scripts/content_originals.py)",
        ],
        "1.0.58": [
            "주제 연구 보고서 13편(viewer/data/reports.json)에서 내부 폴더 경로·작업용 문구·파일 해시 표를 지우고, 앞선 조사 초안의 서술을 「기존 통설 서술」로 적은 표기와 조사 때 물음의 「1년 정도」를 「통상적 추정」으로 적은 표기를 바로잡음",
            "일본 이야기 보고서에 빠져 있던 자료 3건을 연결함(보고서 연결 자료 합계 419 → 422건)",
            "공개하면 안 되는 글자가 있으면 scripts/build_reports_data.py와 scripts/test_viewer_logic.mjs가 실패하게 함",
        ],
        "1.0.57": [
            "1~12차 수집 콘텐츠 통합 목록(v2.0.0 · 확정 532건: 8~9차 영어권 32건 동기화 + 10차 보저 중령 23건 + 11차 1차 보완조사 139건 + 12차 2차 보완조사 118건, 핵심 판독 도판 43장 전수 연결)을 구축하고 뷰어 데이터(viewer/data/contents.json · 도판 104장 · 원문 24개 · 관리번호 280건)와 200건 단계 확장 목록을 반영함",
            "대한의원 실물 표기·인장·현판·지도 카탈로그 104건(실물 도판 79건 · 원문 텍스트 25건, 전체본·1:1 상세본 158장)을 viewer/data/inscriptions.json 및 「표기·인장」 탭·건물 상세 연계로 통합하고 이체자(啚→圖·舘→館) 검색을 지원함",
            "연구자가 파편화된 개별 카드 대신 전체 맥락을 바로 읽을 수 있도록 주제별 종합 연구 보고서 13편(viewer/data/reports.json: 보저 중령·지석영 팩트체크·촉탁 법제·한국인 의료진·영업면허·판임관·불령선인·영어권·졸업생 등 419건 연계·도판 93장·미열람 분리 57건)을 통합 검색 1순위와 전용 보고서 읽기 창(전문·수록 1차 자료·도판 모아보기·미열람 분리 4구획)으로 반영함",
        ],
        "1.0.56": [
            "시대 구분을 빈 해 없이 이음: 0기 ~1907 · 1기 1908–1910 · 2기 1910–1925 · 3기 1926–1945 · 4기 1946–1967 · 5기 1968–1977 · 6기 1978–2001 · 7기 2002–현재. 2기 세부 시점은 1916·1923·1925, 3기는 1928·1936·1945",
            "2기 건물을 설계도대로 고침: 남서쪽 건물을 부속의학교(1909년 신축, 2층 목조)와 1923년 개축 뒤의 시료 외래 진료실(2층 벽돌)로 나누고, 관사 2종·영안실과 작은 목조 건물들을 새로 넣음(국가기록원 도면)",
            "4·5기 벽돌 정문과 5기 수위실(1968년 사진 · 국가기록원 병원 배치도), 7기 돌기둥 정문(2026년 9월 거리 사진), 6기 정문(추정)을 새로 넣음. 옛 정문은 1～3기에만 나옴. 1968년 정문 사진의 카메라를 문기둥 6점으로 다시 구함",
            "시대별 3D 도로를 지도에 그려진 길의 위치와 폭에 맞추고 색을 등고선과 구별되게 바꿈(scripts/early_roads/fit_to_map.py). 2기 1910～16의 끊긴 길을 앞뒤 시기 지도로 잇고, 1917～25의 기본 지도를 1922 경성도로 바꿈",
            "구 공업전습소 본관을 바로 뒤 현대 건물 자리에서 실제 자리(OSM w776794475)로 옮기고, 경성의학전문학교·고등공업학교·중앙시험소·경성제국대학 건물 74동을 국가기록원 배치도(1916～1939년)대로 다시 놓음",
            "1936·1937·1951·1970 지도의 대학로 둘레를 길·하천과 함께 제자리로 옮기고(scripts/map_builders/east_fix.py) 6·7기 지도의 본관 표시를 고침. 본관 때문에 늘려 둔 기준점 한도 7개를 원래 값으로 되돌림",
            "뷰어에서 이제 쓰지 않는 모델 파일 12개를 뺌(블렌더 원본은 둠)",
        ],
        "1.0.55": [
            "창경궁 전각 23동(홍화문·명정전·명정문·통명전·환경전·양화당·월근문 등)의 블렌더 원본·GLB를 넣음(12-20～12-21 hoho0912/기본레이어-추가작업 작업, 12-21 05:02 사용자 합격 기록 뒤 뷰어 설치분 포함). 모델 목록 blender/master_models.json 107→128, 모델이 가리키는 무늬 파일 34장",
            "명정전·명정문을 0～5기 화면에도 보이게 함(building_years.csv의 keep 예외를 calc로), 창경궁 이름표가 두 번 뜨던 32건이 0건이 됨",
            "내부 서버 scripts/serve_viewer.sh가 html·js·css·json을 no-store로 보내고 If-Modified-Since를 무시하게 함(다른 작업 폴더의 파일이 브라우저 캐시에 남던 일)",
            "2～4기 정문 모델(daehan_main_gate_era24)은 고친 직후 검사에 걸려(3기 길 위 36%, 2기 시료병실과 95% 겹침) 이 판에 넣지 않음",
        ],
        "1.0.54": [
            "제1.0.52·1.0.53판(hoho0912/기본레이어-추가작업 가지에서만 만들어 GitHub 공개본으로 올렸던 판)을 원본 main에 합침. 공유 규칙 파일(CLAUDE.md·GEMINI.md·scripts/check_after_change.py)은 main 쪽 새 판을 씀",
            "GitHub PR #1: 1기(1908) 시계탑 동·남·서 3면 가시범위 정보 레이어(2m 격자 352,000칸 · viewer/data/clock_visibility_1908.json · viewer/js/clock_visibility.js, 처음에는 꺼짐)와 GLB 404 뒤 다시 불러오기에 cache: 'reload'를 넣음",
            "GitHub PR #2: 1기 지도에 장서각 RD04548(1908.4 창경궁급비원평면도)을 결합하고 단독 비교 레이어(1908_changgyeong)를 더함, 1기 창경궁 3D 길을 평면도 원로로 고침, 3기 기본 지도를 1937 1:10,000 경성지형도(1937_topo)로 바꾸고 3기 길을 그 지도에서 땀(1936_parcel은 비교 레이어), 3D 특징점 8점과 MAP_ANCHORS 8종, 창경궁 담장을 5단 담장으로 바꿈",
            "GitHub PR #3: 보저 중령(1909～1910 대한의원 입원) 1차 자료군 23건과 도판 11장을 contents/boger_1909_1910/에 넣음(뷰어 콘텐츠 목록 manifest_combined.json에는 아직 넣지 않음)",
        ],
        "1.0.53": [
            "1기(1908) 대한의원 정문·대칭 곡선 벽돌담·세로 大韓醫院 문패·문위소(수위실) 블렌더 원본 모델(blender/daehan_main_gate_1908.blend · daehan_main_gate_1908.glb · 외부 텍스처 5종)과 1908 개관식 기념 사진첩 「정문」 프리셋(preset_1908_main_gate)을 추가함(건물 5,670동 · 고유 GLB 225종 · 공용 외부 텍스처 62종 · 프리셋 68종)",
            "정문을 1기 창경궁 앞 큰길 동쪽 북쪽 갈림길(-157.29, 99.50 · 큰길 평행 9.1° · 땅 43.16m)에 확정 배치하고(남쪽 갈림길은 본관 시계탑과 40.6° 각도 충돌로 11갈래 전수 불통과), 1:1 격자 재판독 12점과 시계탑 실측 3점으로 카메라를 정합함(RMS 8.77px · 가로폭 0.78% · 대각선 0.63%, realign_presets.py gate 통과 · 48% 중첩 확인 맞음)",
            "문위소(수위실)를 1908 사진의 반박공 함석지붕·철제 용마루 장식·노출 목골 형태로 복원해 확정 카메라에 맞춰 위치·크기 보정(외벽 3.44×4.75m · 용마루 4.77m · 첨탑 5.46m · 북측 벽돌담 최단 평면 거리 0.692m)하고, 위치·크기·정합 기록 문서(대한의원_1908_정문_문위소_복원정합기록.md)와 검증 이미지·평면 기하 도식 9건(docs/gate_1908_realign_20261219/)을 함께 수록함",
            "scripts/check_after_change.py에 건물의 해당 시대 3D 도로 겹침 검사(buildingOnRoad)와 기존 기준선(viewer/data/road_overlap_baseline.json)을 추가함",
        ],
        "1.0.52": [
            "2기 화면에 전기(1910～1920)·후기(1921～1923)를 가른 근거를 안내 글로 넣음(문화재청 《대한의원본관 실측조사보고서》 2002, 62쪽 표2.2·63쪽). 경성의학전문학교 4동의 준공을 1917년으로 고치고(『京城醫學專門學校一覽』 大正14年판 沿革略), 2·3기 화면의 세부 연도 범위를 연도 대장의 준공·철거 연도에서 계산함",
            "2기 전기 화면에 1913 지적원도 「垈」 필지의 추정 민가 351채(초가·기와·일본식)를 넣음. 참고 주택은 국립중앙박물관 유리건판 7352(1925)·엽서 40105이고, 원본은 blender/context_pack_e2_00.blend. 대학천 물길과 1913 도로를 피해 놓았고, 기와 ㄷ자 집의 지붕은 날개가 이어지게 고침",
            "0～2기 화면의 등고선 그림을 1922년 추정 등고선(viewer/assets/maps/overlay_contours_1922.png)으로 바꾸고 더 굵고 진하게 그림. 3～7기는 기존 등고선 그림 그대로",
        ],
        "1.0.51": [
            "발굴조사·수리보고서 원문 PDF 10개와 옛 지도·항공사진 원본(검증 마친 것과 검증 기록을 찾지 못한 것을 폴더로 나눔)을 구글 드라이브(unrealmuseum1909, 링크가 있는 모든 사용자 · 뷰어)에 올리고, viewer/data/download_links.json에 보고서 4개의 파일 링크와 폴더 링크 4개를 적음. 발굴조사 상세 창 「보고서 원문」 줄에서 바로 열림",
        ],
        "1.0.50": [
            "GitHub 공개 저장소 준비: three.js에서 뷰어가 쓰는 파일만 viewer/vendor/three/에 넣고(MIT 라이선스 포함) 불러오는 경로를 그쪽으로 바꿈. 그전에는 git에서 빠진 viewer/node_modules에서 불러와 저장소만 받으면 뷰어가 열리지 않았음",
            "발굴조사 상세 창에 「보고서 원문」 줄을 더함: 보고서 원문 PDF(구역 3곳, 4개)는 저장소에 넣지 않고 구글 드라이브에 두며, 링크는 viewer/data/download_links.json의 url 칸에서 읽음. 링크가 비어 있으면 파일 이름과 크기만 보임",
            "저장소 맨 위에 .nojekyll·뷰어로 넘기는 index.html·README.md를 두고, 기록 파일과 에이전트 지침 파일을 뺀 공개용 커밋을 만드는 scripts/publish_github.py를 더함",
        ],
        "1.0.49": [
            "화면 오른쪽 아래에 판 번호와 확정 시각을 늘 보임. 「지도 설정」에 시대별로 쓴 지도 표(지도·덮는 범위·바깥에 깐 지도)를 넣고 줄을 누르면 그 지도로 바뀜",
            "이야기·기록의 설명 글에서 작업용 표현(우리 폴더와 파일 이름, 건물 코드, 수집 경위, 「육안」)을 걷어 내고 문장 끝을 「-다」로 맞춤: scripts/build_contents_data.py의 다듬기 규칙과 scripts/contents_text_fixes.json 고침표(27건). 수집 폴더의 글은 고치지 않음",
            "시점이 2초 넘게 그대로이면 화면을 1초에 4번만 다시 그림(탭을 여러 개 열어 둘 때의 부하를 줄임)",
        ],
        "1.0.48": [
            "내부 연구용이어서 이용 조건과 관계없이 조사자료를 실음: 영어권 원문 글 파일 24개를 상세에서 열 수 있게 하고, 수집 폴더에 저장하지 않았던 그림 가운데 26건(29장)을 원 주소에서 받아 sources/contents_images/에 두고 실음. 이용 조건 칸은 그대로 보임",
            "첫 화면 왼쪽 위에 지금 시대의 자료 수(건물·이야기와 기록·옛 사진·발굴조사)를 보이고 누르면 그 목록이 열림. 왼쪽 위 「처음 화면」 단추, 상세 창의 「← 뒤로」, 사진 막대의 「← 사진 닫고 돌아가기」로 앞 화면과 첫 화면에 돌아감(Esc도 같음). 건물 몸체를 눌러도 그 건물 쪽으로 시점이 옮겨 감",
        ],
        "1.0.47": [
            "건물을 고르면 건물마다 다른 쪽에서 봄(viewer/js/viewpoint.js): 그 건물이 나온 옛 사진이 있으면 사진을 찍은 쪽, 없으면 윤곽의 긴 변 가운데 앞이 트인 쪽(비슷하면 남쪽)에서 조금 비켜 서서 보고, 다른 건물이 시선을 가리면 반대쪽으로 비키거나 더 높이 올라감. 그전에는 모든 건물을 남서쪽 한 방향에서 보았음",
        ],
        "1.0.46": [
            "수집 콘텐츠 252건(한국·일본·영어권의 인물·사건·신문·문학·그림)을 지도에 합침: scripts/build_contents_data.py가 콘텐츠-수집 폴더의 통합 목록(1.9.0)을 viewer/data/contents.json으로 바꾸고, 옛 6개 시대 번호를 뷰어의 8개 시대로 옮기며, 공개 이용 그림 33장을 함께 실음. 사진 정합에 이미 쓴 9건은 그 옛 사진 항목에 설명을 합침",
            "검색창 하나로 건물·이야기와 기록·옛 사진·발굴조사를 함께 찾음(viewer/js/explore.js). 이야기를 누르면 그 시대와 이어진 건물로 옮기고, 건물을 누르면 그 건물의 이야기와 옛 사진이 나옴",
            "화면을 첫 화면 → 목록 → 상세 → 접힌 칸의 단계로 다시 짬: 첫 화면에는 3D 지도·검색창·시대 막대·단추만 두고, 정합 오차·해상도·좌표·높이·범례는 「지도 설정」·「사진 비교」와 상세 안의 접힌 칸으로 옮김. 촬영 위치 표시는 끈 채로 시작함",
        ],
        "1.0.45": [
            "3기 1936 대경성정도(1936_parcel) 북측 제2호 도엽 스테이징 3회 검증·승격 및 결합(전체 피복 78.05%→96.57%, 핵심 구역 97.83%→100.0%), 병원 구역 별도 4자유도 유사변환 조각 정합(병원 주축 6점 RMS 34.46m→1.27m · 길 5점 2.58m 유지; 부속·날개 7점 11.67m, 의학부 미이동 20.54m, 외곽 별동 3동 22.72~35.88m 분리 기재) 및 2기 1913 연건 09호 모눈 감쇄 적용",
            "6기 1996 서울시 항공 정사영상(1996_ortho · map_1996_ortho.jpg, 스테이징 3회 검증·승격, 독립 검증 6점 RMS 1.72m, 6기 도로 공용) 추가로 0~7기 배경지도 14종 체계(High 6종 · Standard 8종) 완성, 정사영상 용량 상한 2.0MB 복원(1989 q=88 1.98MB · 1996 q=90 1.68MB · 2020 q=80 1.91MB, 1:1 화질 확인) 및 원도 실측 밀도 정정(1989·1996 2.113px/m · 2020 4.226px/m), 1989 보안 가림 숲·1906 오차 예외(5.96m·7.41m)·정사영상 도로 표기 화면 안내 반영",
            "1936·1946·1968 재정합 도로 선택 병합(--only 1936,1946,1968, 비대상 39개 키 보존) 및 1951 누락 도로 38선 보완·충신동 오정렬 4선 교체(roads1951 30→64선), scripts/map_standards.py에 피복률 검사(전체 90%·핵심 100%, 부분도 4종 제외)·A급 한도 2.0m/3.0m 복원(1906 유일 예외)·병원 검증점 분리 기재 검사를 추가함",
        ],
        "1.0.44": [
            "0~7기 배경지도 선정·해상도 공식 기준(배경지도_선정해상도_기준.md · scripts/map_standards.py)을 정립하고 check_after_change.py에 check_map_standards() 상시 검사를 추가함: 지도식 기본 통일·등고선 내장 분리(embeddedContours=0)·1시대 1고유 대표 지도(8종 무중복)·원도 유효 밀도 4등급(T1~T3·미달)·출력 2단계(High 6400×3520 4.0px/m 6종 · Standard 3200×1760 2.0px/m 7종)·확대 배율 상한 2.0배·13종 지도×13종 고유 3D 도로 1:1 연동 및 WebGL 4장 LRU 텍스처 캐시(dispose) 적용",
            "0·1·2·3기 고해상도화 및 부분도 외곽 1922 경성도 혼재 제거: base_hillshade.jpg·overlay_contours.png를 국토지리정보원 2023 1:5,000(terrain_now_2023.json) 기반으로 교체하고, 0기 1906_madeungsan·1기 1908_blueprint를 6400×3520(4.0px/m)으로 상향, 2기 1913_cadastral을 북측 연건 02·08·13호와 동측 동숭 12·13호를 결합한 12도엽(6400×3520)으로 확장(2기 1916↔1922 세부연도 전환 시 1913_cadastral↔1922_topo 자동 연동), 3기 1936_parcel을 제5호+제4호 모자이크 결합(6400×3520) 및 4자유도 유사변환(독립검증 2.58m·내부 LOO 24.07m→4.47m)으로 재정합하며 모든 부분도 외곽 여백을 해당 시기 terrain_periods.json 순수 중립 지형 음영으로 통일함",
            "4~7기 배경지도 재편 및 정사영상 전 영역 확장: 프린스턴대 도서관 공개 IIIF에서 4기 1946 AMS L951(14893×12607, 1.27px/m, 유사변환 독립검증 3.01m)과 1947~50 항공사진 측도 1951 AMS L952 서울북부도(12105×9245, 1.25px/m, 유사변환 독립검증 4.72m, 4기 기본)를 스테이징 3회 검증 후 승격(sources/external_maps/era45_20261216/)하고, 5기 1968_seoul은 기준점 교정(독립검증 7.79m→5.75m) 및 임시 대용(fallback) 사유 명시로 분리했으며, 6기 전용 디지털 지도(1989_era6_map, 6400×3520, 건물 3,455동·라벨 40개·2004년 이후 건물 제외)·7기 현대 디지털 지도(present_osm, 6400×3520, 건물 3,600동·라벨 44개)와 1600×880m 전 영역 서울시 정사영상 2종(1989_ortho 독립검증 0.74m · 2020_ortho 독립검증 0.68m)을 구축함",
        ],
        "1.0.43": [
            "1913년 1:600 지적원도 7도엽(1913_cadastral)의 도로 매핑을 기존 1922 경성도(map1922) 공유에서 전용 도로 키(map1913)로 분리하고, 무왜곡 1913 7도엽의 道 필지(창경궁로·영희전 동남 진입 도로·연건동 31~319번지 내부 골목·원남동 북단 골목·대학천 서안 도로 및 교량)와 川 필지(대학천)를 실측한 scripts/early_roads/roads_1913.json(도로 89선·하천 1선·전차선 0선·지명 이름표 9건, 병원 28번지 내부 임의 길 0건, 7도엽 외곽 roads_1908 간선 연결)을 신설해 viewer/data/vectors.json에 병합함(타 시대 31개 기존 키 해시 일치 확인)",
            "viewer/assets/maps/map_1913_cadastral.jpg를 3200×1760 px(2.0 px/m)에서 6400×3520 px(4.0 px/m, 7도엽 구간 3000×2400 px, quality=92)로 상향하고, scripts/build_geodata.py의 mosaic_1913(ppm=8.0, 6000×4800 px)에서 가는 필지 먹선과 한자 지번(v<205 alpha=255 고대비 먹선, 종이 바탕 alpha=236 한지 불투명도)을 보존해 아래 1922 등고선 간섭을 억제함(기준점 잔차 RMS 0.14m·내부 LOO 0.22m·독립 검증점 4점 RMS 1.76m 유지, MAP_URLS 캐시 쿼리 ?v=2026-12-16-v1043)",
            "0기(1906) 마등산실형도 기주 채색 활성 상태로 1913_cadastral 등 타 지도로 중첩 비교할 때 1906 측량 구역 내부 옛길(r06_* 11선, 통내대로 제외)이 구획 사이 빈 띠를 채우며 기주 범례 도로 토글과 연동되도록 viewer/js/madeungsan_overlay.js와 viewer/js/app.js를 보완하고(1906_madeungsan 기본 화면 중복 방지), scripts/test_viewer_logic.mjs에 9종 지도×9종 고유 도로 키·roads1913·6400×3520 해상도·0기 내부 옛길 중첩 단언을 추가함",
        ],
        "1.0.42": [
            "1913년 1:600 지적원도 7도엽(1913_cadastral)의 비선형 TPS 보정을 제거하고, 베셀-1841 중부원점 도곽 모자이크(E 199,500~200,250m · N 452,600~453,200m · 4.0 px/m)를 국토지리정보원 표준 베셀-1841→WGS84 측지변환 기반 6기준점 무왜곡 유사변환(scale=4.0039 px/m · 회전 -0.0003° · 기준점 잔차 RMS 0.14m · 내부 LOO 0.22m · 현존 문루·골목 독립 검증점 4점 RMS 1.76m)으로 재투영함(scripts/build_geodata.py --only-1913 · viewer/assets/maps/map_1913_cadastral.jpg · viewer/data/map_calibration_metrics.json)",
            "1906년 《마등산실형도》(1906_madeungsan · 장서각 RD04549)에서 측량 구역 밖 신작로와 1906~1913년 확장 구간을 제외하고, 1906년 관·민지 전부 외곽 경계·창경궁 궁장과 무왜곡 1913년 연건동 28번지가 공유하는 외곽 경계점 7점만으로 4자유도 유사변환(scale=3.9739 px/m · 회전 +14.3021° · 기준점 잔차 RMS 5.11m · 내부 LOO 7.41m · 독립 검증점 3점 RMS 5.96m) 재정합을 완료함(viewer/assets/maps/map_1906_madeungsan.jpg)",
            "구·신 1906 유사변환 합성 변환(S = T_new o T_old^-1, 배율 1.0465 · 회전차 +2.25°)으로 0기 기주 10종 + 영희전 11개 범주(32폴리곤 · 송림 20점 · 초지 36점 · 도로 75선 · 천수 2선 · 이름표 12건)를 새 1906 좌표계에 1:1 재정합하고 영희전 남측 경계 및 통내대로·동북 능선 이음매 정합, 전체 도로·천수 수목 비침범 0건, 캐시 쿼리(?v=2026-12-16-v1042) 및 단위검사 검증 단언을 반영함(scripts/build_madeungsan_1906_overlay.py · viewer/data/madeungsan_1906_legend.json · viewer/data/vectors.json · viewer/js/app.js · scripts/test_viewer_logic.mjs)",
        ],
        "1.0.41": [
            "0기 《마등산실형도》 기주(記註) 10종(관유원야·관유택지·민유경지·민유택지·도로·천수·경사지·송림·초지·관민지 전부) 및 원도 북측 기재 구역 영희전(永禧殿 · 1916 실측 배치도 외담장 기준) 전 항목을 채색 표기하고, 범례·3D 구역 태그·당시 지명·도로 이름표에 「당시용어(한자, 한글의미)」 병기를 적용함(viewer/data/madeungsan_1906_legend.json · viewer/js/madeungsan_overlay.js · viewer/js/app.js · viewer/style.css)",
            "0기 구역 내 무작위 사면 수목(treesGroup)이 도로·경지 위에 놓이던 현상을 차단하고(0기 구역 내 임의 수목 숨김 + 전 시대 도로 침범 방지), 원도 송림(20점)·초지(36점) 기호를 먹선 실측 위치에만 배치해 도로·천수 침범 0건을 자동 검증함",
            "0기 구획 채우기(4m 사각 격자 계단 → Earcut 삼각분할 + 1:4 중점 세분화 ≤2.8m), 경계선·파선·빗금(1px THREE.Line → 안티앨리어싱 3D 리본 메시), 도로 선형(Centripetal Catmull-Rom 곡선 보간 + 마이터 보정 + 반원 끝캡)을 교체해 계단·꺾임·폭 좁아짐을 해소하고 천수(川水) 개별 토글을 연동함",
        ],
        "1.0.40": [
            "0기 《마등산실형도》(1906.7 · 장서각 RD04549) 원도 기주(記註) 10종(관유 원야·관유 택지·민유 경지·민유 택지·도로·천수·경사지·송림·초지·관민지 전부 경계)을 정합 도면(map_1906_madeungsan.jpg) 10m 격자 위에서 1:1 재실측해 3D 지형 밀착 벡터 오버레이(viewer/data/madeungsan_1906_legend.json · viewer/js/madeungsan_overlay.js · 31개 구획 · 44개 송림/초지 기호)와 좌측 기주 10종 개별 토글 범례 카드로 추가함",
            "0기 도로망(scripts/early_roads/roads_1906.json → vectors.json roadsEra0 74선 · streamsEra0 2선)을 정합 도면 기준 1:1로 전면 재정합하고 원도에 없던 1922 갈림길(r08_395_west_branch)을 제거했으며 통내대로 동변 천수(川水)를 추가함",
        ],
        "1.0.39": [
            "대한의원 창건 이전 단계인 0기(1906 · 대한의원 이전)를 디지털 3D 지도 타임라인 맨 앞에 신설하고, 한국학중앙연구원 장서각 소장 《마등산실형도(馬登山實形圖)》(청구기호 RD04549 · 광무 10년 7월 · 한성부 기수 김한표 측도 · 1:1,200 · 다운로드 원문이미지 3843×2611 px)를 기준점 7점 유사변환(기준점 잔차 RMS 5.20m · 독립 검증점 3점 RMS 5.51m · 내부 LOO 7.47m)으로 정합해 지도 레이어(1906_madeungsan · viewer/assets/maps/map_1906_madeungsan.jpg)로 추가함",
            "0기(1906) 전용 도로·지명 이름표(roads_1906.json → roadsEra0·roadLabelsEra0: 마등산(馬登山)·함춘원(含春苑)·책응소(策應所)·통내대로(統內大路)·신작로(新作路)·영희전(永禧殿)·창경궁(昌慶宮)·민유지(民有地))를 연동하고, 1906년 이전 기존 전각 29동(영희전 일곽·창경궁·종묘)만 표시하되 대한의원 본관·병동·앞마당 원형화단은 숨김 처리함",
        ],
        "1.0.38": [
            "영희전 중삼문 줄의 이름에서 1900년 영희전도에 없는 「재실 정문(齋室 正門)」을 빼고 「중삼문·제관방·동행각」으로 고침. 그림에는 그 문에 「門」만 두 번 적혀 있고, 의궤 칸 수 목록의 「正門二間」을 그 문으로 본 것은 추정이라고 설명에 적음",
        ],
        "1.0.37": [
            "영희전 신문 옆 행각을 남아 있는 신문(현 함춘문)의 실측 크기로 푼 유리건판 7366·7364에 맞춰 낮추고(북 48.70m · 남 49.45m) 칸마다 창과 문을 사진대로 고침. 북쪽 행각 유리창은 1924년 뒤 화면에만 보이는 모델(yonghuijeon_wing_glass_1925.glb)로 나눔",
            "중삼문을 양옆 제관방보다 약 2.1~2.3m 높이 솟은 솟을대문으로 고치고 문 위쪽 세로 살창과 X자 각재를 넣음. 시기마다 땅 높이가 달라 중삼문 줄(yonghuijeon_jungsammun.glb)과 중삼문 밖 어로(yonghuijeon_eoro_1908.glb · yonghuijeon_eoro_1925.glb)를 외삼문 모델에서 나눔",
            "1925년 유리건판: 7366 신문 앞면을 새로 넣고 7363 카메라를 실측 점으로 다시 구함. 7359의 이름을 신문에서 중삼문으로 고침. 카메라를 확정하지 못한 4장(7352·7353·7359·7362)에 「촬영 자리 확인 안 됨」을 표시함",
            "없어진 건물의 높이를 사진에서 구하는 도구 scripts/photo_height_from_camera.py를 더하고, 고친 직후 검사의 「떠 있음」 항목에서 다른 건물 벽에 붙는 부속 모델(attachedTo)을 구별함",
        ],
        "1.0.36": [
            "영희전 모델 7개를 다시 만듦: 정전·이안청을 팔작지붕으로(1900 의궤 품목, 1925 유리건판 7353), 신문을 2023 실측도면대로(가운데 줄 각기둥·문, 풍판 없음), 어재실·예재실·영처소·외삼문·중삼문·향대청·전사청을 의궤 칸 수·유리건판·1916 배치도에 맞춤. 남행각과 수복청 쪽 건물의 겹침 4.3m를 없앰",
            "1～3기 영희전 앞마당 땅을 1925년 추정 높이로 고침(월대 앞 45.25m·신문 앞 44.88m, 유리건판 7364에서 구한 값, ±0.15m). 2024 도면의 지금 높이와 다르게 둠. 정전 길·계단을 이 땅에 맞춤",
            "유리건판 7364 카메라를 신문 점 8개와 월대 앞끝·길 선으로 다시 구함(6.99px, 사진 정합 검사 통과). 7352·7353·7359·7362·7363은 앞 카메라 그대로이고 검사 불통과",
            "4·5기 약학대학 건물을 서쪽 21.4m·북쪽 9m 옮겨 신문과의 겹침을 없앰(1968 시가도가 그 구역에서 동쪽 20～23m·남쪽 8～10m 밀려 있음)",
        ],
        "1.0.35": [
            "1~7기 지형 파이프라인 오류사항(1~6·8·9·14번 및 격리실 동남 절개 비탈) 전수 수용: 6기 남측 보존 셀(era6_south_pre2004.json 286셀) 정적 이관으로 클린 2회 빌드 SHA-256 일치 달성, 병원 터 경계 안팎 506쌍 단차 악화(>2.0m) 0쌍 해소, 영희전 1~3기(46.07m)·4~5기 1차 성토(46.75m)·6~7기(47.41m) 분리 및 1:600 북동 주곡선 1묶음(-5/-6선) 보정 투입, 1957 등고선 사면 38/47점 반영 및 1948~49 암거 4선 하향 배수 검증, 카메라 발치 인공 융기(59.65m) 제거·1908 배면 우하단 풀숲 비탈 복원·격리실 동남 절개 비탈(1.89m 단차, iso_1908·corridor_e_ext_1916 발자국 보호) 및 실측 격자 차분 원장 기록(terrain_sources_used.json)",
            "비맥락 GLB 204종(공면 검사 예외 2종 제외 202종 Draco 압축, 204종 내장 텍스처 0건·공용 외부 텍스처 57종 참조) 최적화 완료(비맥락 총용량 80.78→13.31MB -83.53%, 1기 초기 로딩 38.90→3.25MB -91.65%) 및 model_swap.py accept 자동 최적화 연동, 서 제3호 병실 북쪽 계단 사료 차이 대조표 보완",
            "check_after_change.py에 실측 차분 원장 대조·병원 터 경계 단차 506쌍·1948~49 암거 4선 하향 배수 상시 검사 3종 추가, 뷰어 2기 세부 시기 전환 바(1916 전기 / 1922 후기) 및 현재 선택 시대 사진 시야 콘 기본 필터링(1기 5개, 전체 보기 보조 토글 제공) 구현, 전 건물 groundY·114점 3D 특징점·59종 프리셋(preset_1908_rear_wards·preset_1960_old_wards_aerial·preset_1968_main_gate) 재정합 완료(check_after_change ok=true · 단위검사 PASS)",
            "연건동 일대 발굴조사 연혁 통합 지도(2004~2025 · 16개 구역 · DAU-EXMAP-v1.0.1)를 제1.0.35판 3D 지형복원 뷰어(viewer/index.html · viewer/data/excavation_zones.json · viewer/js/excavation.js)에 통합: 16개 발굴·시굴·입회조사 구역과 4·11·13번 실측 내부유구·보존구획(subPolys)을 연도별 땅 대장(terrain_periods.json) 및 기복 배율 연동 곡면 지형에 밀착시키고 상단 [발굴조사 16] 토글·좌측 색인 탭(6종 필터·번호 배지 토글·전체 평면/7기 대조 이동)·3D 구역/배지 클릭 상세 인스펙터를 연동",
        ],
        "1.0.33": [
            "영희전 일곽 재검증·동향(서좌동향 +9.20°) 36칸 맞배지붕 정전·월대·쌍어로·이안청·복도각 및 어재실·예재실·영처소·수복청·외삼문 전용 GLB 6종 재구축, 1~3기 당대 공식 명칭 영희전(永禧殿) 통일(6~7기 서울 경모궁지·함춘문 분리), 1925년 국립중앙박물관 유리건판 6종(건판 7352·7353·7359·7362·7363·7364) 시프트 렌즈 PnP 정합 등록(총 59종 프리셋)",
            "1~5기(1908~1977) 대한의원 본관 앞마당을 근대 원형화단·진입석축(daehan_front_plaza_early.glb, DEM 드레이핑 밀착)으로 분리하고 6~7기(1978~현재)에만 현대 분수 광장 및 새 본관 남측 로비 상부 진입 데크(55.85m)를 연결, 6기 지형(terrain_periods.json 행 7 1,553칸: 북측 구 병동 터 지상 주차장 51.80~51.95m·경모궁지 41.35m) 복원 및 1~4기 ward_w1 공중 부양(0.00m)·패드 수직 단차·북동 패치 닫힌 웅덩이(0개) 해소",
            "3기 전기(1928, 행 3·구 목조 병동) 대 후기(1936, 행 4·1935~1936 개축 RC 병동) 상단 전환 토글 및 건물 세부 연도 필터 구현, 2023 발굴 3-건물지 기반 1913 정신병실(psych_ward_1913) 위치 정합 및 1919 증축 2동 추가, w613392454 1~5기 오노출 제거·전 건물(5,313동) groundY 및 전 프리셋(59종) aglM 동기화(드리프트 0종·미분류 등급 0동)",
        ],
        "1.0.32": [
            "자료정리_20261210·contents의 대한의원 사진을 가른 정합표(자료정리_20261210/대한의원_사진_정합표.md, 133장 가운데 정합 대상 50·이미 등록 18·대상 아님 65)에 따라 사진 52장(보고서 12쪽 4장 포함)을 정합해 프리셋을 12종에서 64종으로 늘린 뒤, 같은 원판에서 나온 사진 11종을 빼 53종으로 정리함(out/preset_dedupe_20261213/report.md). 사진마다 뷰어 화면에서 3D 윤곽선을 사진 위에 그려(out/photo_align_20261212b/inspect/shoot.py·edges.py) 겹치는 것을 확인함(묶음 그림 final0～9.jpg)",
            "사진과 달랐던 모델을 사진·도면대로 고침: 1924 구 외래진료소(outpatient_1924)를 남향 Ш자형 2층으로, 그 터에 1978년 이전 옛 땅 48.8m(dem_pre1978_patch.json), 동쪽 날개채 남동 팔각 돔(annex_east)을 실측·스캔 값으로, 새 본관 세 모델(r19282599·_1978·_1977_const)을 광장 해발 55.5m 위 13층(처마 98.45m)으로, 4·5기 병동을 1935～1940년 철근콘크리트 2층 병동 4열과 가운데 복도(ward_rc_r1～r4·corridor_rc_center_s·n)로 바꾸고 목조 병실·복도 19동은 1～3기에만 둠(building_years.csv)",
            "뷰어: 동쪽 날개채 팔각 탑은 건물 자료의 turret.yearTo 해까지 보임(eastTurretVisible), 공사 중 새 본관은 1973년보다 앞선 사진에서, 수술동(굴뚝 포함)은 1929년보다 앞선 사진에서 숨김(PRESET_YEAR_FROM), 5기에도 구 외래진료소 터는 옛 땅(dem_pre1978_patch.json extraEras), 새 프리셋 이름표·방향 글을 사진에 찍힌 건물과 카메라 값으로 다시 씀, 본관 배면 가운데 잔디밭에 현대 나무를 두지 않음. 모델 시도 합격 처리(model_swap.py accept)는 바뀐 모델과 새 모델만 검사하게 고침",
        ],
        "1.0.31": [
            "1978년 새 본관을 짓기 전 시대(1～4기)의 본관 북쪽 병동 터를 옛 땅 높이로 그림: 지금 땅 높이 자료에는 그 터에 해발 61～63m 둔덕이 있는데 1908년 배면 사진에서는 평평한 마당이어서, 바뀌는 칸만 적은 덧자료(viewer/data/dem_pre1978_patch.json, 서쪽 53.4m～동쪽 51.6m, 근거는 그 사진의 벽 아래 높이)를 두고 뷰어가 1～4기에 그 값을 읽음. 4기와 5기 사이를 오갈 때 땅과 건물을 다시 놓음(viewer/js/app.js · scripts/match_photo.py · scripts/apply_pre1978_ground.py)",
            "1908년 배면 전경 사진을 프리셋 preset_1908_rear_wards 로 넣음(보고서 p-188 수록본, 촬영 자리 병동 북서쪽 언덕 해발 62.3m, 북북서→남남동, 가로 화각 70.4°). 계산은 가로 좌표만으로 카메라 평면 위치를 구하고 수평선으로 높이를 정함(out/photo_align_20261212/)",
            "촬영 위치 찾기 작업 창 맨 위에 지난 계산 설명을 넣음: 사진과 맞는지 판정과 오차, 하늘색 원·붉은 점·노란 선의 뜻, 사진 대각선의 2%(이 세션이 정한 기준) 넘게 어긋난 쌍을 큰 순서로 4개까지 어긋난 방향(3D 점이 더 높음·낮음·옆으로)과 함께 적고, 그 쌍의 번호와 목록을 붉게 표시. 맞지 않을 때 쌍을 하나씩 빼고 다시 계산해 한 쌍만 빼도 오차가 절반 아래로 줄고 다른 쌍보다 뚜렷이 작으면 그 쌍을 먼저 다시 찍으라고 알림(viewer/index.html · viewer/js/app.js · viewer/style.css)",
        ],
        "1.0.30": [
            "촬영 위치 찾기에서 3D 건물을 누르면 누른 자리 가까이(화면 14px·3D 4m 안)의 모델 꼭짓점에 붙여 「모서리」로 적고, 가까운 꼭짓점이 없으면 「벽면 한 점(모서리 아님)」으로 따로 적음. 계산 결과의 오차율이 3%를 넘거나(이 세션이 정한 값, 등록된 11종은 0.8% 이하) 렌즈 중심·높이가 허용 범위 끝에 걸리면 「계산 완료」 대신 「사진과 맞지 않음」과 오차가 큰 점 3개를 보이고, 저장 칸에서 「기준점 다시 고치기」를 저장보다 앞에 둠(viewer/js/app.js · viewer/style.css)",
        ],
        "1.0.29": [
            "「촬영 위치 직접 찾기」를 오른쪽 좁은 칸의 작은 사진(CSS 설정값 기준 가로 약 310px · 세로 190px 이하)에서 화면 왼쪽 절반의 큰 작업 창으로 옮김: 창이 열리면 좌우 패널을 숨기고 3D 지도의 가운데를 오른쪽 절반으로 옮기며, 사진은 휠 확대(최대 16배)·끌어서 옮기기·돋보기로 원본 화소 단위까지 찍을 수 있고 끌기는 점 찍기로 세지 않음(viewer/index.html · viewer/style.css · viewer/js/app.js)",
            "계산한 촬영 위치와 사진을 서버 없이 이 브라우저 저장소(IndexedDB)에 저장·제목과 연도 고치기·기준점 다시 고치기·지우기를 하고, 새로고침 뒤에도 프리셋 목록 「내가 저장한 사진」과 3D 지도 📷 표시에 남김. 쓸 곳이 없던 개발용 「결과 복사」·「시점 JSON 복사」 단추를 지우고, 비교 사진이 없을 때 사진 투명도·비례격자를 끄며, 지표면 눈높이 범위를 700m까지 넓히고, 건물 상세 배지를 범례와 같은 한글 이름으로 바꿈(scripts/serve_viewer.sh는 고치지 않음 · scripts/qa_interactions.mjs 57/57 PASS)",
        ],
        "1.0.28": [
            "1기(1908) 바탕 지도를 청색 청사진(p-194.png)에서 동일 원판의 따뜻한 한지 톤 먹선 원도(국가기록원 제19호 대한의원배치도 nak_1906_daehan_plan_19.jpg, 투영변환 8기준점 잔차 RMS 0.27m · 독립 검증점 4점 RMS 0.27m · 테두리 24px 페더 합성)로 교체해 주변 1922 경성도 지형과의 시각적 이질감을 해소(scripts/build_geodata.py · viewer/assets/maps/map_1908_blueprint.jpg · viewer/data/map_calibration_metrics.json · viewer/index.html · viewer/js/app.js)",
            "전 시대(1~7기) 병동 복도 9건의 명칭에서 혼용되던 「회랑」·「장랑하」·「복도」 표기를 현대 한국어 기준 「복도」(서쪽/동쪽 연결복도 · 취사장 연결복도 · 병동 중앙/북쪽 동서 횡단복도 · 서쪽/동쪽 북단 연결복도)로 통일하고 건립 당시 표기(장랑하·도랑하·랑하) 및 2002 실측조사보고서 표기(회랑)는 상세 설명과 괄호 주기에 보존(scripts/build_catalog_and_presets.py · viewer/data/building_years.csv · viewer/data/buildings.json)",
            "우측 「촬영 각도 · 카메라 매칭」 카드에서 초기 역할이 중복되던 「즉시 PnP 정합」 단독 버튼과 1928년 도판 고정 기본값을 제거해 「외부 사진으로 촬영 위치 찾기」 단일 진입 버튼으로 통합하고, 외부 사진을 불러왔을 때만 파일명 표시·창 여닫기·사진 비우기가 가능한 「촬영 위치 직접 찾기」 패널이 열리도록 정리하며 영문·전문 약어(PHOTO VERIFIER · PnP)와 2단계 비율 좌표 숫자를 쉬운 한국어 안내로 바꾸고 상공 조감(1,800m 이내)에서도 하늘색 기준점 핀(⊕)과 클릭 통과 건물 이름표가 함께 보이도록 개선(viewer/index.html · viewer/style.css · viewer/js/app.js · scripts/qa_interactions.mjs 53/53 PASS)",
        ],
        "1.0.27": [
            "1기(1908 대한의원 창건) 1:300 청사진(report3 p-194·국가기록원 제19호)·원설계도(병1·병17·잡1·本53)·1908 개원기념 사진첩(p-188·p-189) 실측 대조에 따라 1기 병원 건물 14종을 전용 1:1 Blender GLB로 교정·신설하고 연도 대장(building_years.csv 16행 추가)·자료 등급(apply_years_and_grades.py GRADE_BY_PREFIX 보완)·카탈로그(buildings.json 총 5,308동 · 1기 45동 · 고유 GLB 205종)에 통합: 취사장 연결회랑 원위치(corridor_kitchen_1908, 1기 전용) 및 본관 좌우 측면 화강석 경사로(daehan_main_side_ramps_1908, 1기 전용) 신설, 중앙 동서 횡단회랑(corridor_x_mid_1916, 남·북 비상구 포함 1~5기) 및 본관 동북측 소사실·탕비소·공중변소·ㄱ자 회랑(ward_aux_se_1916 → ne_aux_1908.glb, 1~3기) 복원, 동·서 주회랑 9척 폭·중정 대칭 포치(corridor_w/e_1908.glb) 및 2~4기 북측 연장 회랑 접속 정렬, 동·서 제1·2·3호 병실 6동 유형별 목조 하견판벽·우진각 지붕 전용 GLB(ward_1908_t1~3_w/e.glb: 제2호 남외측 허위 익부 제거·서3호 치수선 오독 해소·동1~3호 정위치 보정), 북측 전염병실(iso_1908_orig.glb: 적벽돌 본채+환기탑 2기+동남 포치+서측 목조 변소·욕실), 취사장·기관실(kitchen_1908.glb: 36×114척 목조 하견판벽 우진각+동측 열주 복도+14.5m 연돌, 모니터 지붕 제거), 약국 중심(+0.58m) 보정 및 비주변 190개 GLB Draco 압축·외부 공용 텍스처(57종, 내장 이미지 0건) 최적화 완료",
        ],
        "1.0.26": [
            "시대별 연혁 탐색 흐름에 맞춰 3D 뷰어 초기 진입 화면을 2기(1910–1923 · 1916_site)에서 1기(1908 대한의원 창건 · 1908_blueprint)로 변경(viewer/index.html · viewer/js/app.js): 초기 선로딩 대상을 1기 건물 41동(고유 건물 GLB 32종 + daehan_front_plaza.glb 1종 = 33종)으로 전환하고, scripts/qa_interactions.mjs G0_LazyLoad 초기 진입·지연 로딩 검사 기준을 1기(1908_blueprint)에 맞춰 갱신",
        ],
        "1.0.25": [
            "전 시대 일괄 선로딩 제거 및 시대별 지연 로딩 도입(viewer/js/buildings.js · viewer/js/app.js · viewer/style.css): 초기 진입 시 2기 건물 98동(GLB 48종)만 선로딩하고 타 시대 전환 시 ensureEraModelsLoaded()로 미로드 GLB만 비차단 지연 로딩(#era-loading-pill 표시)하며, 와이어프레임·고스트 머티리얼 15,918개를 공용 3종으로 통합(초기 2기 진입 HTTP 요청 5,941→114건 -98.1%, GLB 요청 5,238→48건 -99.1%, 초기 전송 324.58→19.13 MiB -94.1%, JS 힙 799.2→214.26 MiB -73.2%)",
            "주변 마을(context) 5,060개 개별 비압축 GLB(176.25 MiB)를 시대 조합별 15개 공간 청크 번들(context_pack_*.glb, 26.59 MiB, -84.9%)로 통합·머티리얼 중복 제거·Draco 압축(KHR_draco_mesh_compression, edgebreaker, 14/10/12 양자화)하고 manifest.json 5,306건(meta.nodeName·version 2026-12-12-v1025) 및 뷰어 오프라인 DRACOLoader·O(1) nodeName 추출을 연동(scripts/pack_context_glbs.mjs · viewer/assets/models/manifest.json)",
            "비주변 177개 GLB(134.14 MiB)의 중복 내장 텍스처 671장(55.93 MiB, GPU RGBA 677.73 MiB)을 SHA-256 중복 제거해 viewer/assets/textures/ 고유 57종(3.70 MiB, GPU RGBA 63.73 MiB)으로 외부 분리하고 공면 게이트 대상 2종(r19282599_1978.glb · r19282599.glb)을 제외한 175종에 Draco 압축을 적용해 10.59 MiB(텍스처 포함 14.29 MiB, -89.3%)로 축소, GLTFLoader 공용 외부 텍스처 캐시 플러그인으로 57종 각 1회 로드·GPU 단일 공유 구현(scripts/optimize_non_context_glbs.py · 초기 WebGL 텍스처 355→46개 -87.0%, 직접 사용 파일 합계 5,279개 334.78 MiB→294개 65.76 MiB -80.4%, qa_interactions.mjs 50/50 PASS · qa_zfighting.mjs 4/4 PASS)",
        ],
        "1.0.24": [
            "전 시대(1~7기 · 8종 지도 · 73건) 지명·도로 이름표 표기를 단일 규칙 「한글 읽음(당시 지도 한자 인쇄)」으로 통일하고, 이름표 원본(scripts/build_catalog_and_presets.py · scripts/early_roads/ 하위 8개 생성 스크립트 · merge_into_vectors.py)에 name_ko·name_print·note 칸을 분리 저장한 뒤 vectors.json을 재생성(도로 선형·건물 변경 0건). 화면 글자는 viewer/js/app.js formatRoadLabelText() 한 곳에서 조합해 한자만·한글만 전환이 쉽도록 구조화하고, 영어 로마자와 설명 괄호는 마우스 올림 글(title)로 이전",
            "이름표 색 기준을 「색 하나에 뜻 하나」로 통일(.label-3d.road-label 청록 분기 제거해 전 시대 지도 지명·도로 단일 청색 둥근 알약, 카메라 이름표 .label-3d.camera-label 분리)하고 좌측 「지형 · 고지도 레이어」 패널에 기존 화면 낱말 기반 6종 색 기준 범례(#label-color-legend)를 신설해 지도 인쇄 이름표(선택 불가)와 클릭 선택 건물·고사진 시야 콘을 구분 표시",
            "하단 상태 표시줄의 중복 판 번호(#hud-edition)를 제거해 상단 #brand-edition-badge 및 문서 제목(title)만 유지하고, scripts/qa_interactions.mjs에 7시대×8지도 이름표 로마자 부재·한글(한자) 형식·계산된 배경/테두리 색 일관성·범례 표시·#hud-edition 부재 자동 검사를 추가",
        ],
        "1.0.23": [
            "1기(및 4·5기)에서 「도로 색 (지도 연동)」 해제 시 도로·지명 이름표(景慕宮 등)가 함께 숨겨지며 영희전 건물 이름표(영희전 정전·영희전 북측 재실 동채·영희전 동북측 수직사)가 번갈아 바뀌던 버그 수정: 도로·지명 이름표를 도로 색 토글과 분리해 「건물·도로 이름표」에만 연동하고, 이름표 겹침 정리(updateLabelPinDeclutter)에서 건물 이름표를 우선 배치하며 좌·우 패널 및 상·하단 바 안전 영역 밖·화면 밖 이름표 잘림을 제거(viewer/js/app.js)",
            "뷰어 전수 상호작용 검증에서 확인된 결함 13건 일괄 수정: 4~7기 외곽 주변건물 안내문 표시·문구 정비(7기 숨김 해소), 지형 기복 배율 재구축 후 수목 해제 유지 및 window.__APP__ 라이브 게터화, 3D 우클릭 선택 차단 및 빈 땅 좌클릭 선택 해제, 시대 전환·외곽 주변건물/소실 윤곽 해제 시 고아 선택 테두리(highlightBox) 정리, 고사진 프리셋 1인칭 노란 테두리 제거·조감 중복 시야콘 제거·수동 시대 전환 비교 단추 동기화·화각/눈높이/보행자 잠금 해제, PnP 정합기 시대별 특징점 필터링 및 역산 후 닫기 토글 정비, 1440px 상단 바·분할 막대 겹침 해소(viewer/js/app.js·viewer/index.html·viewer/style.css)",
            "판올림 후 브라우저 구판 캐시(제1.0.21판 잔류) 및 로컬 서버 GLB 동시 요청 ERR_CONNECTION_RESET 44건 해소: index.html CSS/JS 버전 쿼리(?v=1.0.23) 자동 갱신, app.js JSON fetch no-cache, buildings.js 동시 로드 상한 6, serve_viewer.sh ThreadingHTTPServer(queue=128)·no-cache 헤더 적용",
            "뷰어 44개 상호작용·회귀 전수 검수기(scripts/qa_interactions.mjs: 1번 버그 재현·7시대×8지도·11종 체크박스·선택·11종 프리셋·PnP·레이아웃·캐시·오류 0건) 신설 및 scripts/build_version_manifest.py 판 검사 게이트 연결",
        ],
        "1.0.22": [
            "메인 상단 제목 3줄의 영문·코드·축약 전문용어를 쉬운 한국어 표기로 정비하고 총 건물 동수(5,306동)를 동적 반영(viewer/index.html·viewer/js/app.js·scripts/build_version_manifest.py)",
            "1~7기 및 8종 고지도 레이어별 3D 도로망을 20m 격자 타일 기준으로 재실측·재구축하고 지형 표피 도면(state.mapLayer)과 1:1 자동 연동(좌측 #map-road-meta에 도로 기준 지도 표시): 1~3기 도로 채색 신설, 1·2기 서쪽 큰길의 홍화문·선인문 침범 해소, 3기 북쪽 도엽 이음매(z=-262) 단절 및 1~3기 건물 관통(1기 3건·2기 15건·3기 30건) 해소, 2기 1922_topo와 1916_site 혼입 분리, 4·5기 roads1968의 2025 OSM 혼입·율곡로(19m)·대학천 남단(18~20m) 오정합 해소 및 1946_ams 전용 도로 신설(전 시대 3D 건물 충돌 0건, viewer/data/vectors.json)",
            "5기(1968–1977) 새 본관(r19282599_1977_const)과 구 병동 물리적 관통 4건 해소: 1973년 현장 사진·당대 신문에 맞춰 남측 구 병동 공존을 유지하되 부지 내부 관통 2동(ward_w3·keijo_inf_ne_1931) 5기 제외, 서측 복도 5기 변형(corridor_w_era5) 분리, 5기 새 본관 저층 기단을 1989 정사영상 원형 남벽(z=-97.5m)·동벽·공사 서벽(x=-58.5m, keijo_psych_1927.glb 처마와 3.16m 이격)으로 축소해 GLB 재생성(총 5,306동 전량 Blender GLB·뷰어 상자 0동)",
            "원거리 원근 시점(거리 1,357m 이상)의 본관 옥상·계단탑·기단 외벽 Z-fighting 해소 및 자동 검수 추가: viewer/js/app.js에 logarithmicDepthBuffer: true와 고도·거리 연동 camera.near(1.0~18.0m) 적용, 6·7기 서울대학교병원 본관(r19282599_1978.glb·r19282599.glb)의 13층 X자 병동 역전 옥상(-3.5cm → 처마 슬래브 위 +30cm 녹색 우레탄 및 둘레 4면 흰색 난간 분리)·붉은 벽돌 계단탑(2.5cm → 37.5cm)·북측 헬리패드(24분할 중공 고리 +17cm)·기단 창띠(8cm → 15cm)·7기 로비/응급실 면 간격 정비 및 재생성, GLB 공면 빌드·판 검사기(scripts/check_glb_coplanar.py)와 원거리 WebGL 2프레임 Z-fighting 검출기(scripts/qa_zfighting.mjs) 신설",
        ],
        "1.0.21": [
            "서울대학교병원 본관(6기 모델)의 완공 달을 1978년 12월에서 7월로 고침 — 《대한의원본관 실측조사보고서》(2002, 문화재청) 58쪽 「1978년 7월 완공」에 맞춤. 건물 이름과 설명 2곳.",
        ],
        "1.0.20": [
            "건물 자료에 준공·철거 연도 칸(built·demolished·builtText·yearSource·yearVerifiedBy)과 자료 등급 칸(dataGrade: 실측 2·사진 17·윤곽 5,274·가르지 못함 12동)을 넣음. 연도 대장 viewer/data/building_years.csv 119동(한 해로 읽힌 준공 연도 49동) 가운데 41동은 시대 칸을 연도에서 계산(시대의 끝 해에 있었는가)하고 78동은 손으로 적은 값을 둠",
            "연도에서 계산해 시대 칸이 바뀐 건물 13동: 창경궁·종묘 전각 11동(양화당·환경전·통명전·정전·전사청·숭문당·석복헌·함인정·경춘전·한정당·영춘헌)을 1～5기에도 넣고(명정전·명정문은 일곽 모델과 겹쳐 넣지 않음), 왕룡기숙사(1967)를 4·5기에, 의과대학 제2연구동(1970)을 5기에 넣음. 1～3기 화면 자료가 바뀜(전각 11동). 모델·좌표는 바꾸지 않음",
            "scripts/apply_years_and_grades.py(후처리, 생성 스크립트 끝에서 함께 돎)·scripts/check_era_consistency.py(판 올림과 --check-only가 먼저 돌리는 검사)·scripts/model_swap.py(모델 시도 전 저장과 되돌리기)·scripts/build_era_source_table.py(시대별 자료표) 신설, 뷰어 건물 상세 칸과 건물 목록에 자료 등급·연도 표시"
        ],
        "1.0.19": [
            "서쪽 날개채(annex_west)의 철거 시점 서술을 《대한의원본관 실측조사보고서》(2002, 문화재청) 67쪽(1979.8.24 현상변경, 철거공사 1980.5.8～5.28)에 맞추고, 신문·웹진의 1978.9·1979.2～3 기록은 「다른 자료의 기록」으로 따로 적음. 3기 이름에서 「(1980 철거)」를 뺌. 6기 안내 글의 ②·③ 제목을 같은 기준으로 고침(모델·좌표·시대 칸은 바꾸지 않음)"
        ],
        "1.0.18": [
            "6기(1978–2001) 캠퍼스 비주변마을(category != context) 118동 전수의 준공 연도와 근거를 서울대병원·서울대 의대·치대 연혁, 당대 신문 기사, report3(2002) 그림 3.3·A-003(2001 종합배치도), 1989·1996 서울시 정사영상 지붕 대조로 전수 정리(campus_era6_years.csv)하고, 2001년 이후 준공이거나 1996 정사영상 지붕 근거가 없는 9동(w1027666926·w380863264·w1214916505·w1214940242·w1214940244·w1214940245·w1445743593·w1488534054·w1556492541)을 6기에서 제외(유지 109동), 60동 출처 갱신 및 1978년 이전 준공·4·5기 관계 기록",
            "7기 본관 남측 광장 전용 평탄 바닥면(era7MainPlazaGroup, 7기 한정·전체 DEM 미변경)을 추가해 2012 본관 사진의 주차장·로비 바닥 높이에 맞추고, 건물 상·하부 대응점 20쌍(하부 11쌍 포함)으로 scripts/match_photo.py solve(--mode shift) 카메라를 재계산(RMS 1.14%, 기준점 5곳 중 하부 2곳 포함 전 항목 1.2% 이내)",
            "어린이병원(w415939728) 북서·남서 윤곽을 서울시 공식 건축물(tl_spbd_buld #20686·#20983)과 2020·1996 정사영상 지붕에 맞춰 수정하고 GLB를 재작성(snuh_history03_pop01.jpg P4 시점 유지 확인), snuh_children.jpg 카메라는 원경 10쌍 + 도로·횡단보도·정류 섬 바닥점 8쌍으로 재계산(camPos [99.95, 55.86, -109.91], 연결통로 인접, RMS 1.65%)해 왼쪽 아래 도로·횡단보도·정류 섬 배치를 복원"
        ],
        "1.0.17": [
            "4기(1946–1967)·5기(1968–1977)·6기(1978–2001) 주변 마을 건물 높이를 시대별 자료(webzine201709_menu6-5.jpg·1968 서울특별시가도·1989/1996 서울시 정사영상)에 맞춰 재산정하고, 7기(2004–현재) 주변 마을 높이와 모델은 변경하지 않은 채 시대별 전용 .glb 1,612건을 분리 제작해 buildings.json(총 5,305동·전 시대 뷰어 상자 0동)과 manifest.json에 분리 매핑",
            "4·5기 주변 마을은 1968 시가도 명칭 기재 대형 기관 12건(landmark_buildings_1968.csv)을 분리 관리하고 일반 시가지 건물을 4기 1~2층·5기 1~3층(층고 3m·낮은 박공/기와/평지붕)으로 조정, 6기 5층 이상 후보 237동은 1996 정사영상 지붕·그림자 개별 대조(village_heights_era456.csv)로 유지 98동·저층 교체 132동·제외 7동 판정, 2001년 이후 준공 호텔 3동(오라카이 2019·메이플레이스 2014·브루클린 2025) 및 신축 문화·복지시설 6동을 4·5·6기에서 제외",
            "7기 서울대병원 본관(r19282599) 남측 로비를 2012 사진 기준 낮고 넓은 유리 상자·상단 철골 차양·영문 현판(SEOUL NATIONAL UNIVERSITY HOSPITAL)·평면 캐노피로 고치고, 삼성암연구동(w1556492614, 2000.3 준공 10층) 외관·높이(47m)와 전경 나무숲을 보강, scripts/match_photo.py solve(대응점 12~13쌍)로 2012 본관(RMS 1.16%)·2014 응급실(RMS 1.53%)·snuh_children.jpg(RMS 1.06%, 기준점 ③ 치과병원 w1027666925 동일 건물 0.06%) 카메라를 재계산",
        ],
        "1.0.16": [
            "4기(1946–1967)·5기(1968–1977) 화면에 1968 서울특별시가도(map_1968_seoul.jpg) 기준 3D 도로망(280구간)·복개 전 대학천(흥덕동천)·창경로 전차 궤도·서울특별시고시 제1093호(1966.11.26) 근거 1960년대 도로명 이름표(체크박스 연동)를 추가하고, 1968 시가도 주황색 시가지 칠 구역과 1989 정사영상 판별 기준의 주변 마을 건물 1,336동을 4·5기(4기 1,433동·5기 1,415동)에, 1989·1996 정사영상 지붕 판별 기준의 주변 건물 2,710동을 6기(3,477동)에 전량 블렌더 GLB로 반영",
            "서울대학교병원 본관을 5기 공사 중 골조·비계·타워크레인(r19282599_1977_const, 간판·유리증축 없음), 6기 1978 준공 원형(r19282599_1978, 간판·유리증축 없음), 7기 현재 모습(r19282599, 2012 남측 곡면 녹색 유리 로비·출입 캐노피·옥상 간판, 2014 남동 청록 유리 응급의료센터·EMERGENCY 차양, snuh_children.jpg 흰 외벽 직부 붉은 세로 간판 및 전경 숲·주차장·정류장 섬)으로 시대 분리하고 연결통로 카메라 간섭(하늘 검은 사각형)을 제거",
            "옛 치과병원을 1970.1 개원 서측 창경로변 7층 치과대학·부속병원(dental_college_1970, 5기)과 1989.8 창경국민학교 이전 후 1993.5 준공한 동남측 8층 치과병원(old_dental, 6기 전용)으로 분리, 1960년대 의대 본관(snu_med_main_1960s) 지붕·옥탑·동측 포치를 webzine201709_menu6-5.jpg 대조로 보정, 7기 목록의 의대 본관 [소실] 오기 제거 및 구역 1~4 서울시 공식 자료 누락 건물 3동(방송통신대 본관 서남부 등)·경계 OSM 건물 31동 보강(총 3,693동 전량 블렌더 GLB·뷰어 상자 0동)",
        ],
        "1.0.15": [
            "구역 1~4에서 여러 건물을 덮던 대형 OSM 윤곽 79동(w776794471·w776794474 등)을 서울시 공식 건축물(tile_map:tl_spbd_buld) 개별 윤곽으로 교체하고 50% 중첩 규칙으로 총 3,676동(7기 3,563동) 전량 블렌더 GLB(뷰어 상자 0동)로 갱신, boost_aerial_roof_rgb 색 보정을 제거해 정합 2020 정사영상에서 읽은 원래 지붕 색(회색 지붕 유지) 반영 및 구역 대조 4장 동일 범위·기준점 3곳 정합",
            "어린이병원(w415939728) 은회색 원통 외벽·가는 띠창·간판과 옆 주황색 테라코타 대한외래 지상출입동(w1409124974 Daehan Center) 재작성, 본관-어린이병원 연결통로 시점(snuh_children.jpg) 흰 응급의료센터 건물과 붉은 세로 「응급의료센터」 간판 구현, 서울대병원 본관(r19282599) 경사 지형 표고에 맞춘 저층 기단 창·수평 띠 연장으로 하부 창 없는 회색 벽 제거, 구 치과병원(old_dental)을 1989·1996 정사영상과 report3 그림3.3 #5의 본관 동남측 실제 위치로 정정",
            "1~3기 의대 모델(keijo_med_main·keijo_med_east_quad·keijo_med_west_basic)을 변경하지 않고 4·5기 전용 1960년대 밝은 석조 ㅁ자 의대 본관(snu_med_main_1960s)과 기초의학교실(snu_med_basic_w_1960s) 모델을 분리 제작하여 webzine201709_menu6-5.jpg 사선항공사진과 정합",
        ],
        "1.0.14": [
            "1946–1967(4기 · 서울대 의대 부속병원)과 1968–1977(5기 · 새 본관 공사) 두 시대를 새로 넣고 기존 4·5기를 6기(1978–2001)·7기(2004–현재)로 밀어 전체 7시대 945동 체계로 개편(작업 R 조사표 table_era3_survival.csv 93동 판정·table_new_1946_1977.csv 1968 시가도 윤곽 신축 5동·1970 치과대학병원·1974 의학도서관·1975 종합실습동·1977 공사 중 새 본관 반영)",
            "1968 시가도 바닥 윤곽과 1960년대 항공사진(webzine201709_menu6-5.jpg·report3 사진2.4)·당대 신문 기사를 기준으로 해방 후 신축 5동(new_pharm_col_u_1958·new_med_south_wing_1960s·new_pharm_south_annex_1968·new_med_se_wing_1960s·new_changgyeong_elem_n_1960s)의 블렌더 GLB 모델을 제작하여 전 시대(1~7기) 뷰어 상자 건물 0동 유지",
            "4기·5기·6기 시대 안내 칸과 서쪽 날개채(annex_west) 설명에 report3 원문 및 구병동 3단계 철거(1978.9 선철거 착수 → 1979.2~3 구병동·서쪽 날개채 본체 해체 → 1979.8.24 현상변경 허가·1980.5.8~5.28 본관 서벽 접합부 56평 철거) 1차 원문 인용 반영, 상단 시대·건물 동수 동적 집계 전환",
        ],
        "1.0.13": [
            "본관 서쪽 1928～1930 건물군(keijo_hosp_surg_1930)의 남은 4곳을 사진 2.4대로 고침: 창을 두 개씩 붙인 무리와 세로 벽기둥으로, 南家 남쪽 끝 서쪽 면 차양 창, 북쪽 날개 계단탑 자리, 굴뚝 자리·밝기, 사진에 없는 지하 줄 창 뺌",
        ],
        "1.0.12": [
            "본관 서쪽 1928～1930 건물군(keijo_hosp_surg_1930)을 원래 제작 스크립트 blender/build_era23_split.py의 build_keijo_hosp_surg_1930()으로 다시 만듦: 1928～29 설계도(지붕 평면 22726 등, 1/100)의 평면·벽돌 단수 높이와 2002 보고서 사진 2.4의 겉모습(층별 창·난간 두른 평지붕·계단탑·차양·뜰·굴뚝)",
            "manifest.json keijo_hosp_surg_1930 항목의 version·offset([0, 0.47, 0])·source를 고침. buildings.json의 평면 값은 그대로",
        ],
        "1.0.11": [
            "기존 수집 자료 1,085건을 sources/ 여러 폴더에서 자료정리_20261210/의 종류별 폴더 6개(옛사진·엽서, 도면, 지도·항공사진, 문헌·신문·보고서, 보고서 쪽그림, 3D모델링·지형)로 옮기고 폴더마다 목록.md를 둠",
            "scripts/build_geodata.py·build_catalog_and_presets.py가 원본 자료를 자료정리_20261210에서 이름으로 찾도록 경로를 고침(src 함수)",
        ],
        "1.0.9": [
            "대한의원 본관 몸체 남쪽 현관·1층 결원 아치 창·익랑 2층 까치발 처마 창과 동·북·서면 세부, 시계탑 전망대 창 유리 밝기를 HS248 3D 스캔·A-011~A-014·사용자 사진에 대조해 고치고(out/body_v109/), 새 본관·특징점(landmarks_3d.json) 기준으로 고사진 프리셋 11종을 다시 풀어 대응점 파일과 포갬 캡처를 저장(out/presets_v109/)",
            "주변 건물 9종(ward_1908·ward_1908_w·annex_east·annex_west·keijo_med_main·w776794476·hamchunmun·keijo_med_east_quad·keijo_univ_south_hall·w380863263) 보완 및 구 공업전습소(w776794476) 사진 동일 시점 대조(out/release_v109/gongup/)와 고증 범위(대한의원·총독부의원·경성제대 부속의원 중심) 확정 반영",
            "서울대학교병원 배치도(.dwg) 대조를 거쳐 동쪽 날개채(annex_east) 바닥 윤곽을 실측 20꼭짓점(29.47×19.48m·417.9㎡)으로 고치고 manifest.json 오프셋([-2.51, 0.44, -3.44])으로 GLB 위치 유지, 서쪽 증축 동 명칭을 '서쪽 날개채'로 통일, manifest.json 20건 version(2026-12-10-v109)·source 정비 및 1기~5기·프리셋 11종 뷰어 GPU QA 완료(out/release_v109/)",
        ],
        "1.0.8": [
            "대한의원 본관 시계탑 잔여 3곳 보완 — 흰 바탕에 굵은 검은 방사형 로마 숫자(4시 IIII)와 굵은 바늘로 clock_face.png 재작성, 아치 뒤 휜 지붕 재질을 어두운 회록색(copper_skirt_green)으로 변경, 사용자 사진(y=8~10px)·daehan_2025.jpg·A-106 피뢰침 길이 대조로 실물 끝단 높이를 GL+29.360m로 확정 반영",
            "본관 몸체 4면(남·동·북·서)을 HS248 3D 스캔 및 A-011~A-014에 부위별로 대조해 다시 작성 — 4면 모든 칸의 창호 수·폭(0.90~0.92m)·높이·위치와 창 종류별 둘레(2층 브래킷 처마·1층 아치 키스톤·돌출부 1층 평인방·계단실 삼각 페디먼트·북면 무장식 벽돌 아치)를 스캔 실측값에 맞춰 수정, 모서리 가짜 흰 코인 띠 제거 및 적벽돌 필라스터·2층 띠 하부 화강석 주두 반영, 남측 현관 아치 축소(반지름 1.92m·적벽돌 스팬드럴)·2층 난간(GL+5.80~6.80m·흰 난간동자·소형 오지 장식) 반영",
            "작업 C 재작성 모델 9종(ward_1908·annex_east·annex_west·keijo_med_main·w776794476·hamchunmun·keijo_med_east_quad·keijo_univ_south_hall·w380863263)과 본관의 manifest.json version·source 정리, 서측 병동 5동 좌우 반전 전용 모델(ward_1908_w.glb) 분리, landmarks_3d.json 9점 및 photo_match_index.npz 갱신, 뷰어 GPU QA(preset_2025_front 및 1기·2기) 완료",
        ],
        "1.0.7": [
            "사용자 사진(user_tower_photo_20261210.png) 원해상도 재검수에서 지적된 시계탑 6곳(낮고 납작한 12각 돔 옆모습·넓은 시계판과 낮고 넓은 계단형 하부 받침·낮은 회색 2짝 전망대 창·굵은 독립 원기둥과 기둥머리 위 흰 사각 엔타블러처·짧은 화강석 까치발 6개와 검은 처마 윗면·짙은 흑갈색 동판 및 명암 대비)을 3D 스캔 실측값에 맞춰 재작성",
            "본관 몸체 4면(남·동·북·서) 및 지붕을 HS248 3D 스캔·A-007~A-014에 대조해 수정(중앙부·시계탑 남북 0.436m 편차 해소 cy=-4.11m, 본관 외곽 45.80×15.15m, 사각 루버 용마루 환기탑 2기 X=±16.50m, 시계탑 배면 연결 지붕, 계단실 파라펫 곡선 전이부·흰 난간동자 6개, 익랑 박공 높이·백색 화강석 두겁·4방 십자 다락창·완만 아치, 1~2층 회색 창틀 및 풍화 회녹색 선지붕 동판, 탑신 귀돌 미부착 유지 및 배면 굴뚝 없음 확인)",
            "out/tower_v107/ 대조 그림(사용자 사진·부위별 8종·A-043 평면·스캔 4방향·본관 몸체 4면) 및 BVHTree 거리(전체 건물 정렬 중앙값 0.1721m→0.0524m 개선), landmarks_3d.json 본관 34점·photo_match_index.npz 갱신 완료",
        ],
        "1.0.6": [
            "사용자 실물 사진(user_tower_photo_20261210.png), 사적 대한의원 3D 모델링 자료(HS248_Daehan_Hospital,_Seoul_low.obj) 및 A-043·A-010 평면도 대조를 기준으로 대한의원 본관 시계탑 전체(벽돌 몸체 상단·전망대 난간·45° 대각선 독립 원형 기둥 4개 및 붙임 필라스터 4개·백색 몸체와 회색 전망대 문·시계 틀·어두운 동판 아치 처마·45° 모서리 장식·실측 폭 5칸 좌대·12각 평판 이음선 동판 돔·피뢰침)와 색감을 재작성",
            "사용자 사진 동일 시점 비교(out/tower_v106/view_userphoto_vs_photo.png), 부위별 원해상도 8종(out/tower_v106/parts/), A-043 전망대 평면 동일 축척 비교(out/tower_v106/plan_columns.png), 3D 스캔 4방향 비교(out/tower_v106/scan_vs_model_*.png) 및 GL+18.3~27.24m 꼭짓점-스캔 표면 거리(중앙값 0.0410m·95% 0.1599m·최댓값 0.5365m) 산출 완료",
            "시계탑 좌표 변경에 따라 landmarks_3d.json 본관 시계탑 11점(dome_crown·시계판 3점·난간 모서리 4점·하부 코니스 3점)을 갱신하고 3D 표면 특징점 인덱스(scripts/photo_match_index.npz)를 재구축",
        ],
        "1.0.5": [
            "1908 병실 6동(ward_w1~w3·ward_e1~e3)의 모델 근거 표기를 '실측도면 기반'에서 '건립 당시 설계도 참조(설계도와 대조한 그림 없음)'로 정정 — report3 p-190·p-191은 실측도면이 아니라 건립 당시 설계도이고, 모델과 설계도의 대조는 하지 않았음 (모델 형상 변경 없음)",
        ],
        "1.0.4": [
            "대한의원 본관 시계탑 돔을 A-106·A-010 기준 10갈래 볼록 돔(갈래 사이 오목 골, 밑동 2,290mm·높이 1,432mm·최대 외경 약 2,793mm 유지)으로 재조형하고 세로 줄무늬 노멀맵 왜곡을 제거",
            "A-106 기준 정사각 좌대 몸체 5칸(482·570·482·570·482)을 볼록 기둥형 482칸 3개와 뒤로 들어간 평평한 판 570칸 2개로 입체 구현",
            "A-011·A-043·2025년 사진 기준 전망대 난간(면당 14개 조밀 난간동자·중앙 원형장식 받침돌·5,510mm 모서리 첨탑 정렬), 쌍기둥 머리 이오니아 소용돌이 장식, 전망대 창 위 수평 처마(+21.107m) 및 난간 모서리 특징점(landmarks_3d.json)·인덱스(photo_match_index.npz) 갱신",
        ],
        "1.0.3": [
            "문화재청 실측조사보고서 A-010·A-011·A-043·A-106 및 1910·2025년 사진 대조를 통해 대한의원 본관 시계탑 상부(GL+18.318~29.719m: 1단 쌍기둥·시계 아치 처마·오목 구리 지붕치마·정사각 5칸 좌대·10갈래 동판 돔·147mm 목·3갈래 피뢰침) 재작성 및 동일 축척 직교/원근 대조 이미지 3종 생성",
            "시계탑 상부 변경에 맞춰 landmarks_3d.json 본관 시계탑 특징점(dome_crown·south/east/west_clock_dial·spire_tip) 좌표 갱신 및 3D 표면 특징점 인덱스(scripts/photo_match_index.npz) 재구축",
            "128동 GLB 매핑 매니페스트(viewer/assets/models/manifest.json) 및 뷰어·문서 표기에서 근거 없는 '정밀'·'실측 정합' 문구를 제거하고 실제 참조 자료 기준 3분류(실측도면 기반 7동·사진 외관 기반 8동·고지도/OSM 평면 기반 추정 매스 113동)로 정정",
        ],
        "1.0.2": [
            "고지도 7종 원본 스캔에서 정합에 쓰지 않은 별도 독립 검증점 29곳(지도당 4~5점) 좌표를 직접 실측해 독립 검증 오차(RMS 0.52~7.79m)를 산출·표기",
            "PnP 정합기 활성 중 지형 기복 배율 조작 시 3D 실측 핀 표고 즉시 재계산 및 역산 직후 썸네일 재클릭 시 카메라 비행 애니메이션 즉시 정착 보완",
            "터미널용 역산 도구(scripts/match_photo.py)에 브라우저 역산기와 동일한 최소 대응점·분포 경고 및 고고도(--no-agl-penalty) 옵션 동기화",
            "과거 제1.0판 이력 문구의 부정확 표기(전수 TPS·사진 9종) 정정 및 미참조 구판 해시 매니페스트(archive_files_v1.0.0.json 등) 자동 정리",
        ],
        "1.0.1": [
            "뷰어 실행 오류 5건·경고 1건(기복 배율 핀 DOM 누수·와이어 초기화, 정합기 진입/썸네일 재클릭 시 프리셋 잔류, 광장 수목 다중 메쉬 토글, PCFShadowMap) 수정",
            "지도 8종 정합 방식을 TPS 6종·유사변환 1종·OSM 직접 렌더링 1종으로 구분 표기하고 기준점 잔차(0.02~0.40m)와 내부 기준점 교차검증(LOO) 오차를 분리 산출",
            "고사진 시프트 렌즈 PnP 프리셋 10종 단일 JSON(photo_presets.json) 통합, 역산기 최소 대응점·분포 경고 및 고고도 벌점 해제 옵션, 1946·1968 지도 시대 대조 안내 추가",
            "스크립트·Blender 파이썬 7종 상대 경로 전환, 동쪽 날개채 팔각포탑 GLB 좌표 직접 반영, Git 저장소 초기화 및 판본 해시 자동 생성기(build_version_manifest.py) 구축",
        ],
    }
    existing_same = next((h for h in ver_doc.get("editionHistory", []) if h.get("version") == version), None)
    new_hist_entry = {
        "version": version,
        "edition": edition_kr,
        "date": today_str,
        "highlights": default_highlights.get(version) or (existing_same["highlights"] if existing_same else [f"{edition_kr} 무결성 매니페스트 갱신"]),
    }
    hist = [h for h in ver_doc.get("editionHistory", []) if h.get("version") != version]
    ver_doc["editionHistory"] = [new_hist_entry, *hist]
    ver_doc["fileManifest"] = manifest_rel

    with open(VERSION_JSON, "w", encoding="utf-8") as f:
        json.dump(ver_doc, f, ensure_ascii=False, indent=2)
        f.write("\n")

    old_v100 = os.path.join(DATA_DIR, "archive_files_v1.0.0.json")
    print(json.dumps({
        "editionCode": edition_code,
        "fileCount": len(files),
        "totalBytes": total_bytes,
        "presets": stats["presets"],
        "buildings": stats["buildings"],
        "glbMapped": stats["glbMappedBuildings"],
        "uniqueGlbs": stats["uniqueGlbFiles"],
        "manifest": manifest_rel,
        "hasLegacyV100Manifest": os.path.exists(old_v100),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
