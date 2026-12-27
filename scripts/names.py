#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""이름 사전. 같은 사람·건물·기관·사건을 다르게 적은 이름을 이어 준다.

사전: main 작업 폴더의 자료목록/이름사전.csv (한 줄에 대상 1개. 여기서만 고친다)
  대표 이름 · 한자 · 원어     그 대상의 이름
  다른 이름                  그 대상만 가리키는 이름. 어느 것으로 찾아도 함께 찾는다
  여러 뜻이 있는 이름        다른 사람이나 낱말도 가리키는 이름(「구지」는 「연구지」에도 들어 있다). 띄어 쓴 사람 이름의 앞부분(「사토」)은 적지 않아도 여기에 든다. 이 이름으로 찾으면
                             사전의 대상을 알려 주지만, 다른 이름으로 찾을 때 이 이름까지 넓혀 찾지는 않는다
  이어진 자료                people:<인물 관계도 번호> building:<건물 번호> report:<보고서 번호>
건물은 viewer/data/buildings.json 의 이름과 시대별 이름을 함께 읽는다. 사전에 다시 적지 않는다.

쓰는 법
  python3 scripts/names.py find 간호사          이 이름이 가리키는 대상과 함께 찾을 이름
  python3 scripts/names.py search 간호사        뷰어 자료에서 함께 찾은 결과 수와 제목
  python3 scripts/names.py check                겹친 이름, 자료에 없는 이름, 없는 번호를 찾는다
뷰어 검색에는 python3 scripts/build_search_names.py 를 돌려야 들어간다.
스크립트에서는 names.expand("간호사") 가 함께 찾을 이름의 목록을 돌려준다.
"""
import csv, json, os, re, sys, unicodedata

import originals

ROOT = originals.ROOT
DICT = os.path.join(os.path.dirname(originals.LIST), "이름사전.csv")
COLS = ["번호", "구분", "대표 이름", "한자", "원어", "다른 이름", "여러 뜻이 있는 이름", "설명", "이어진 자료"]
KINDS = ("인물", "기관", "소장처", "장소", "사건", "용어", "건물")
# 일본 약자·이체자를 정자로 바꿔 견준다
HAN = {}
_PAIRS = ("総總 医醫 国國 学學 図圖 会會 薬藥 広廣 区區 旧舊 楽樂 伝傳 写寫 真眞 実實 検檢 鉄鐵 竜龍 沢澤 経經 済濟 啚圖 舘館 属屬 県縣 発發 対對 当當 応應 従從 戦戰 帰歸 労勞 営營 "
          "衛衞 駅驛 円圓 価價 仮假 画畫 覚覺 観觀 関關 気氣 帯帶 台臺 単單 団團 断斷 徳德 読讀 売賣 変變 辺邊 浜濱 宝寶 豊豐 満滿 訳譯 予豫 両兩 歴歷 霊靈 亜亞 悪惡 圧壓 囲圍 為爲 栄榮 "
          "鋭銳 奥奧 横橫 温溫 絵繪 拡擴 巻卷 勧勸 顔顏 拠據 挙擧 虚虛 郷鄕 暁曉 勲勳 薫薰 恵惠 継繼 鶏鷄 芸藝 撃擊 険險 献獻 権權 顕顯 験驗 厳嚴 効效 鉱鑛 号號 剤劑 雑雜 参參 賛贊 残殘 "
          "糸絲 歯齒 児兒 辞辭 湿濕 釈釋 寿壽 収收 獣獸 縦縱 粛肅 処處 叙敍 奨奬 将將 称稱 焼燒 証證 乗乘 条條 浄淨 譲讓 嘱囑 触觸 尽盡 粋粹 酔醉 随隨 数數 声聲 静靜 斉齊 摂攝 専專 浅淺 "
          "銭錢 禅禪 双雙 壮壯 捜搜 挿插 争爭 荘莊 装裝 騒騷 増增 蔵藏 臓臟 続續 体體 滞滯 択擇 担擔 胆膽 弾彈 遅遲 虫蟲 鋳鑄 庁廳 聴聽 鎮鎭 転轉 点點 灯燈 盗盜 闘鬪 独獨 脳腦 廃廢 拝拜 "
          "麦麥 抜拔 秘祕 仏佛 瓶甁 払拂 黙默 与與 来來 頼賴 乱亂 覧覽 緑綠 励勵 礼禮 齢齡 炉爐 楼樓 録錄 湾灣 併倂 内內 斎齋 浄淨 清淸 青靑 郎郞 録錄 教敎 産產 強强 毎每 塚塚 神神 緒緖 黒黑 戸戶 "
          "説說 鄭鄭 剛剛 祐祐 尚尙 暦曆 毉醫 敘敍 薫薰 鍾鐘 衆眾 裏裡 京亰")
for _p in _PAIRS.split():
    if _p[0] != _p[1]:
        HAN[_p[0]] = _p[1]
_TR = str.maketrans(HAN)


def fold(s):
    """띄어쓰기·문장부호·대소문자·한자 약자·로마자 부호의 차이를 없앤다."""
    s = unicodedata.normalize("NFD", str(s or ""))
    s = "".join(c for c in s if not 0x300 <= ord(c) <= 0x36F)
    s = unicodedata.normalize("NFC", s).lower().translate(_TR)
    return re.sub(r"[\s·・‧,.'’‘\"“”()（）「」『』《》〈〉\[\]\-‐–—]", "", s)


def split(v):
    return [x.strip() for x in (v or "").split(";") if x.strip()]


_all = None


def load():
    """사전의 모든 대상. 이름 목록은 names(함께 찾을 이름)와 vague(여러 뜻이 있는 이름)."""
    global _all
    if _all is None:
        _all = []
        with open(DICT, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                r["names"] = list(dict.fromkeys([r["대표 이름"], *split(r["한자"]), *split(r["원어"]), *split(r["다른 이름"])]))
                r["vague"] = split(r["여러 뜻이 있는 이름"])
                first = r["대표 이름"].split()[0]  # 띄어 쓴 이름의 앞부분(「사토」)으로 찾아도 그 사람들을 알려 준다
                if r["구분"] == "인물" and " " in r["대표 이름"] and len(first) > 1 and first not in r["names"] + r["vague"]:
                    r["vague"].append(first)
                _all.append(r)
        with open(os.path.join(ROOT, "viewer/data/buildings.json"), encoding="utf-8") as f:
            for b in json.load(f):
                if b.get("category") == "context":
                    continue
                full = list(dict.fromkeys([b["name"], *(b.get("eraNames") or {}).values()]))
                short = [re.split(r"\s*[(（]", n)[0].strip() for n in full]
                _all.append({"번호": b["id"], "구분": "건물", "대표 이름": b["name"], "이어진 자료": "building:" + b["id"], "설명": "",
                             "names": full, "vague": [n for n in dict.fromkeys(short) if n and n not in full]})
    return _all


def lookup(q):
    k = fold(q)
    return [r for r in load() if any(fold(n) == k for n in r["names"] + r["vague"])]


def expand(q):
    """이 이름과 함께 찾을 이름. 사전에 없으면 넣은 낱말만 돌려준다."""
    out = [q]
    for r in lookup(q):
        if r["구분"] != "건물":
            out += r["names"]
    seen, res = set(), []
    for n in out:
        if fold(n) and fold(n) not in seen:
            seen.add(fold(n)); res.append(n)
    return res


def corpus():
    """뷰어에 실린 자료: [(번호, 종류, 제목, 견줄 글)]"""
    def j(n):
        with open(os.path.join(ROOT, "viewer/data", n), encoding="utf-8") as f:
            return json.load(f)
    out = []
    for k, L in (("콘텐츠", j("contents.json")["items"]), ("보고서", j("reports.json")["items"]), ("표기", j("inscriptions.json")["items"]), ("사진", j("photo_presets.json")), ("인물", [{**p, "title": p["name"]} for p in j("people_relations.json")["people"]])):
        L = L if isinstance(L, list) else next(v for v in L.values() if isinstance(v, list))
        for i in L:
            out.append((i["id"], k, i.get("title", ""), fold(json.dumps(i, ensure_ascii=False))))
    return out


def hits(names, C):
    ks = [fold(n) for n in names]
    return [c for c in C if any(k in c[3] for k in ks)]


def check():
    bad, C = [], corpus()
    ids = {"people": set(), "building": set(), "report": {c[0] for c in C if c[1] == "보고서"}}
    with open(os.path.join(ROOT, "viewer/data/people_relations.json"), encoding="utf-8") as f:
        ids["people"] = {p["id"] for p in json.load(f)["people"]}
    ids["building"] = {r["번호"] for r in load() if r["구분"] == "건물"}
    own, none = {}, []
    for r in load():
        if r["구분"] not in KINDS:
            bad.append(f"{r['번호']} {r['대표 이름']}: 없는 구분 {r['구분']}")
        if r["구분"] == "건물":
            continue
        for n in r["names"]:
            k = fold(n)
            if k in own and own[k] != r["번호"]:
                bad.append(f"같은 이름이 두 대상에 있다: {n} — {own[k]}, {r['번호']}")
            own[k] = r["번호"]
            if not any(k in c[3] for c in C):
                none.append(f"{r['대표 이름']}: {n}")
        for x in split((r["이어진 자료"] or "").replace(" ", ";")):
            a, _, b = x.partition(":")
            if b not in ids.get(a, ()):
                bad.append(f"{r['번호']} {r['대표 이름']}: 없는 번호 {x}")
    used = {x for r in load() if r["구분"] != "건물" for x in split((r["이어진 자료"] or "").replace(" ", ";"))}
    bad += [f"인물 관계도에 있고 사전에 없음: {p}" for p in ids["people"] if "people:" + p not in used and p not in ("class1916", "strike1921")]
    return bad, none


def main():
    a = sys.argv[1:]
    if len(a) >= 2 and a[0] == "find":
        q = " ".join(a[1:])
        for r in lookup(q):
            print(f"{r['번호']} [{r['구분']}] {r['대표 이름']} — {r['설명']}\n   함께 찾을 이름: {' · '.join(r['names'])}" + (f"\n   여러 뜻이 있는 이름: {' · '.join(r['vague'])}" if r["vague"] else "") + (f"\n   이어진 자료: {r['이어진 자료']}" if r["이어진 자료"] else ""))
        return 0 if lookup(q) else print("사전에 없는 이름이다.") or 1
    if len(a) >= 2 and a[0] == "search":
        q = " ".join(a[1:]); C = corpus(); one, many = hits([q], C), hits(expand(q), C)
        print(f"「{q}」만 {len(one)}건, 함께 찾으면 {len(many)}건 ({' · '.join(expand(q))})")
        for c in many[:20]:
            print(f"  {c[1]} {c[0]} {c[2][:60]}")
        return 0
    if a == ["check"]:
        bad, none = check()
        kinds = {}
        for r in load():
            kinds[r["구분"]] = kinds.get(r["구분"], 0) + 1
        print(json.dumps({"대상": kinds, "걸린 것": bad, "자료에 나오지 않는 이름": none}, ensure_ascii=False, indent=1))
        return 1 if bad else 0
    print(__doc__)


if __name__ == "__main__":
    sys.exit(main())
