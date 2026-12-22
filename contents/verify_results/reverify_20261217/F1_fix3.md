# F1 추가 보정 보고서 (Fix 3 — 권역 이관·원문 미확인 6건 표기·시대/건물 집계 정합)

- **작업일**: 2026-12-17
- **대상**: (1) 238·239·240번 권역 이관(`EN`→`JP`/`KR`) 및 하위 매니페스트·목록·README 건수 정합, (2) 끝내 열지 못한 6행(32·95·96·97·98·102번) 인용 출처 경로 확인 및 카드·매니페스트·CSV `원문 미확인(열지 못함 — 시도한 길)` 표기 + `verificationStatus` 명시, (3) 241·242·249·251·252번 원문 대목 기준 `era_ids`·`target_building_ids` 정리 및 집계표 재산출.

## 1. 238·239·240번 권역 이관 (`EN` → `JP` / `KR`)

### No. 238 (`en_wiki_kenkichi_yabashi`)
- **수정 파일**: `contents/manifest_combined.json`, `contents/콘텐츠_전체목록.csv`, `contents/콘텐츠_전체목록.md`, `contents/english/manifest.json`(제외), `contents/english/english_catalog.csv`(제외), `contents/english/README.md`(제외), `contents/japan/manifest.json`(편입), `contents/japan/real_figures/index.json`(편입), `contents/japan/real_figures/README.md`(편입), `contents/japan/real_figures/en_wiki_kenkichi_yabashi.md`(신규 카드 생성)
- **고치기 전**: `origin_region=EN`, `original_language=en`, `relative_card_path=english/README.md`, `map_alignment_notes=순수 영어권(비한국·비일본) 8차 수집 자료 — 대한의원 본관 설계자 야바시 겐키치(矢橋賢吉) 정합`
- **고친 뒤**: `origin_region=JP`, `original_language=ja`, `relative_card_path=japan/real_figures/en_wiki_kenkichi_yabashi.md`, `map_alignment_notes=8차 수집 위키 출처를 일본 국립국회도서관(NDL) 공식 기획전 『本の万華鏡』 기록으로 교체한 뒤 일본 권역(JP)으로 이관 — 대한의원 본관 설계자 야바시 겐키치(矢橋賢吉) 정합`

### No. 239 (`en_wiki_snuh_massacre_1950`)
- **수정 파일**: `contents/manifest_combined.json`, `contents/콘텐츠_전체목록.csv`, `contents/콘텐츠_전체목록.md`, `contents/english/manifest.json`(제외), `contents/english/english_catalog.csv`(제외), `contents/english/README.md`(제외), `contents/manifest.json`(편입), `contents/historical_stories/index.json`(편입), `contents/historical_stories/README.md`(편입), `contents/historical_stories/en_wiki_snuh_massacre_1950.md`(신규 카드 생성)
- **고치기 전**: `origin_region=EN`, `original_language=en`, `relative_card_path=english/README.md`, `map_alignment_notes=순수 영어권(비한국·비일본) 8차 수집 자료 — 연건동 구 대한의원·서울대병원 캠퍼스 (한국전쟁 사건) 정합`
- **고친 뒤**: `origin_region=KR`, `original_language=ko`, `relative_card_path=historical_stories/en_wiki_snuh_massacre_1950.md`, `map_alignment_notes=8차 수집 위키 출처를 진실·화해를위한과거사정리위원회 공식 진실규명 결정 보고서로 교체한 뒤 국내 권역(KR)으로 이관 — 한국전쟁기 서울대병원(구 대한의원 본관·병동) 학살 사건 정합`

### No. 240 (`en_wiki_chang_kyongju_yh`)
- **수정 파일**: `contents/manifest_combined.json`, `contents/콘텐츠_전체목록.csv`, `contents/콘텐츠_전체목록.md`, `contents/english/manifest.json`(제외), `contents/english/english_catalog.csv`(제외), `contents/english/README.md`(제외), `contents/manifest.json`(편입), `contents/real_figures/index.json`(편입), `contents/real_figures/README.md`(편입), `contents/real_figures/en_wiki_chang_kyongju_yh.md`(신규 카드 생성)
- **고치기 전**: `origin_region=EN`, `original_language=en`, `relative_card_path=english/README.md`, `map_alignment_notes=순수 영어권(비한국·비일본) 8차 수집 자료 — 영희전 정전 (숙종 어진 봉안) 정합`
- **고친 뒤**: `origin_region=KR`, `original_language=ko`, `relative_card_path=real_figures/en_wiki_chang_kyongju_yh.md`, `map_alignment_notes=8차 수집 위키 출처를 한국학중앙연구원 한국민족문화대백과사전(E0048260)으로 교체한 뒤 국내 권역(KR)으로 이관 — 영희전 숙종 어진 모사 주관화사 장경주(張敬周) 정합`

## 2. 끝내 열지 못한 6행(32·95·96·97·98·102번) 인용 출처 경로 확인 및 원문 미확인 표기

### No. 32 (`news_maeil_191807_nurse_iso`)
- **수정 파일**: `contents/newspaper_articles/news_maeil_191807_nurse_iso.md`, `contents/manifest_combined.json`, `contents/manifest.json`, `contents/newspaper_articles/index.json`, `contents/콘텐츠_전체목록.csv`(`rights_and_usage` 칸)
- **인용·서지 출처 경로 확인**: 수집 당시 열람한 국립중앙도서관 대한민국 신문아카이브 상세페이지(CNTS-00094053837)의 공개 서지·색인 메타데이터(원제·기사위치·색인 키워드·원소장처)에서 가져온 문구이며, 기사 본문 텍스트는 미수록이고 면 이미지 뷰어는 열리지 않음
- **고치기 전 (`summary`)**: 매일신보 1918년 7월 23일자 3면 5단에 실린 기사 「간호부 순직, 전염병실에 근무중」의 서지·메타데이터 기록이다. 국립중앙도서관 대한민국 신문아카이브 상세페이지(CNTS-00094053837)에서 원제, 기사위치(3면 5단), 키워드(平井, 총독부의원), 원소장처(한국연구원)가 확인되나, 본문 텍스트는 미수록이며 원문 면 이미지 뷰어는 열리지 않아 본문 세부 사실은 미확인 상태이다. (원문 열지 못함 — 시도한 길: 국립중앙도서관 신문아카이브 원문 뷰어 viewer.nl.go.kr 20초 타임아웃 · 3면 표지 썸네일 302×400 px 판독 불가 · 국사편찬위원회 한국사DB 매일신보 미수록)
- **고친 뒤 (`summary`)**: 매일신보 1918년 7월 23일자 3면 5단에 실린 기사 「간호부 순직, 전염병실에 근무중」의 서지·메타데이터 기록이다. 카드에 적힌 원제·기사위치(3면 5단)·색인 키워드(平井, 총독부의원)·원소장처(한국연구원)는 수집 때 읽은 국립중앙도서관 대한민국 신문아카이브 상세페이지(CNTS-00094053837) 공개 서지·색인 소개에서 가져온 것이며, 기사 본문 텍스트는 미수록이다. 원문 미확인(열지 못함 — 시도한 길: 국립중앙도서관 신문아카이브 원문 뷰어 viewer.nl.go.kr 20초 타임아웃 · 3면 썸네일 302×400 px 판독 불가 · 국사편찬위원회 한국사DB 매일신보 미수록). 위 표기와 서술은 신문 원문 지면과 맞대어 확인하지 못한 글자이다.
- **고치기 전 (`key_excerpt_or_fact`)**: 매일신보 1918년 7월 23일 3면 5단 원제 「간호부 순직, 전염병실에 근무중」, 아카이브 색인 키워드 「平井, 총독부의원」 (원문 열지 못함 — 시도한 길: 국립중앙도서관 신문아카이브 원문 뷰어 viewer.nl.go.kr 타임아웃 · 3면 썸네일 판독 불가 · 한국사DB 매일신보 미수록; 본문 텍스트 미수록)
- **고친 뒤 (`key_excerpt_or_fact`)**: 매일신보 1918년 7월 23일 3면 5단 원제 「간호부 순직, 전염병실에 근무중」, 아카이브 색인 키워드 「平井, 총독부의원」 [출처 경로: 수집 때 열람한 국립중앙도서관 대한민국 신문아카이브 CNTS-00094053837 공개 서지·색인 메타데이터 | 원문 미확인(열지 못함 — 시도한 길: 국립중앙도서관 신문아카이브 원문 뷰어 viewer.nl.go.kr 20초 타임아웃 · 3면 썸네일 302×400 px 판독 불가 · 국사편찬위원회 한국사DB 매일신보 미수록) — 신문 원문 지면과 맞대어 확인하지 못한 글자]
- **고치기 전 (`CSV rights_and_usage`)**: 퍼블릭도메인 (1918년 발행 신문, 국립중앙도서관 대한민국 신문아카이브 공개 서지·이미지)
- **고친 뒤 (`CSV rights_and_usage`)**: 퍼블릭도메인 (1918년 발행 신문, 국립중앙도서관 대한민국 신문아카이브 공개 서지·이미지) | 원문 미확인(열지 못함 — 시도한 길: 국립중앙도서관 신문아카이브 원문 뷰어 viewer.nl.go.kr 20초 타임아웃 · 3면 썸네일 판독 불가 · 한국사DB 매일신보 미수록)

### No. 95 (`jp_lit_shiga_arusaikingakusha`)
- **수정 파일**: `contents/japan/literature_essays/jp_lit_shiga_arusaikingakusha.md`, `contents/manifest_combined.json`, `contents/japan/manifest.json`, `contents/japan/literature_essays/index.json`, `contents/콘텐츠_전체목록.csv`(`rights_and_usage` 칸)
- **인용·서지 출처 경로 확인**: 서지 사항은 수집 때 확인한 CiNii Books(BN07668424·BA29982726) 공개 서지 소개에서, 수록 장 목차는 국립국회도서관 디지털컬렉션(pid/2429459) 비로그인 공개 목차에서 가져온 것이며, 도서 본문은 미열람
- **고치기 전 (`summary`)**: 적리균 발견자인 세균학자 시가 기요시(志賀潔)의 자서전 서지 참조 항목으로, 1966년 12월 셋카샤(雪華社) '과학자 수상총서 3'(234쪽)으로 간행되었고 1997년 니혼토쇼센터 '인간의 기록 5'로 복간되었다. NDL 디지털컬렉션(pid/2429459) 공개 목차에는 「若い人達に――吾が生涯を顧みて」(p.5), 「赤痢菌発見前後」(p.35), 「エールリッヒ研究室の憶い出」(p.89), 「北里先生のことども」(p.123), 「年譜」(p.227) 등이 수록되어 있다. (원문 열지 못함 — 시도한 길: CiNii Books BN07668424·BA29982726 서지 확인 · NDL 디지털컬렉션 pid/2429459 및 pid/14003013 [국립국회도서관 관내 한정, 공개 목차만 확인] · Internet Archive 0건 · Google Books API 429; 경성 체류기 본문 세부 요약은 실물 도서 열람 전 미대조)
- **고친 뒤 (`summary`)**: 적리균 발견자인 세균학자 시가 기요시(志賀潔)의 자서전 서지 참조 항목으로, 1966년 12월 셋카샤(雪華社) '과학자 수상총서 3'(234쪽)으로 간행되었고 1997년 니혼토쇼센터 '인간의 기록 5'로 복간되었다. 수록 서지는 CiNii Books(BN07668424·BA29982726) 공개 서지 소개에서, 목차 항목(「若い人達に――吾が生涯を顧みて」 p.5, 「赤痢菌発見前後」 p.35, 「エールリッヒ研究室の憶い出」 p.89, 「北里先生のことども」 p.123, 「年譜」 p.227)은 NDL 디지털컬렉션(pid/2429459) 비로그인 공개 목차에서 가져온 것이다. 원문 미확인(열지 못함 — 시도한 길: CiNii Books BN07668424·BA29982726 서지 확인 · NDL 디지털컬렉션 pid/2429459·14003013 관내 한정[공개 목차만 확인] · Internet Archive 0건 · Google Books API 429). 위 서지·목차 소개 외 본문 경성 체류기 서술은 원서 본문과 맞대어 확인하지 못한 글자이다.
- **고치기 전 (`key_excerpt_or_fact`)**: 志賀潔 著『或る細菌学者の回想』(雪華社, 科学者随想叢書 3, 1966.12, 234p; NCID: BN07668424 · NDL DOI: 10.11501/2429459 / 복간본: 日本図書センター, 1997, NCID: BA29982726). 원문 열지 못함 — 시도한 길: CiNii Books 서지 확인 · NDL 디지털컬렉션 pid/2429459(국립국회도서관 관내 한정, 공개 목차만 확인)·pid/14003013 · Internet Archive(0건)·Google Books API(429).
- **고친 뒤 (`key_excerpt_or_fact`)**: 志賀潔 著『或る細菌学者の回想』(雪華社, 科学者随想叢書 3, 1966.12, 234p; NCID: BN07668424 · NDL DOI: 10.11501/2429459 / 복간본: 日本図書センター, 1997, NCID: BA29982726). 공개 목차: 「若い人達に――吾が生涯を顧みて」(p.5) · 「赤痢菌発見前後」(p.35) · 「エールリッヒ研究室の憶い出」(p.89) · 「北里先生のことども」(p.123) · 「年譜」(p.227) [출처 경로: CiNii Books 공개 서지 소개 및 NDL 디지털컬렉션 pid/2429459 비로그인 공개 목차 | 원문 미확인(열지 못함 — 시도한 길: CiNii Books 서지 확인 · NDL 디지털컬렉션 pid/2429459·14003013 관내 한정[공개 목차만 확인] · Internet Archive 0건 · Google Books API 429) — 원서 본문과 맞대어 확인하지 못한 글자]
- **고치기 전 (`CSV rights_and_usage`)**: 저작권 보호·도서관 서지 참조 (서지 정보와 사실 요약만 수록)
- **고친 뒤 (`CSV rights_and_usage`)**: 저작권 보호·도서관 서지 참조 (서지 정보와 사실 요약만 수록) | 원문 미확인(열지 못함 — 시도한 길: CiNii Books 서지 확인 · NDL 디지털컬렉션 pid/2429459·14003013 관내 한정 · Internet Archive 0건 · Google Books API 429)

### No. 96 (`jp_lit_sato_chosen_iikushi`)
- **수정 파일**: `contents/japan/literature_essays/jp_lit_sato_chosen_iikushi.md`, `contents/manifest_combined.json`, `contents/japan/manifest.json`, `contents/japan/literature_essays/index.json`, `contents/콘텐츠_전체목록.csv`(`rights_and_usage` 칸)
- **인용·서지 출처 경로 확인**: 수록된 서지·복각·초출 연재지 정보는 수집·재검증 때 열람한 CiNii Books(BA42060614·BA60499799·BC08036655)·NDL Search·CiNii Research 공개 서지 소개에서 가져온 것이며, 단행본 및 『朝鮮学報』 연재 본문은 미열람
- **고치기 전 (`summary`)**: 대한의원·조선총독부의원·경성의학전문학교 교장을 지낸 사토 고조(佐藤剛蔵)의 의학교육사 저서 서지 참조 항목이다. 1956년 5월 사토 선생 희수축하회에서 간행(123쪽, 도판 4매)되었으며, 1980년 복각판 및 2020년 5월 가나자와분포카쿠 『朝鮮総督府医院年報 : 附.「朝鮮医育史」別巻』(외지 '생명'의 자료집 1, 청구기호 EG231-M255) 복각 수록이 확인된다. (원문 열지 못함 — 시도한 길: CiNii Books BA42060614·BA60499799·BC08036655 서지 확인 · NDL 디지털컬렉션 단행본 미수록 · NDL Search 및 CiNii Research에서 초출 연재지 『朝鮮学報』 제1~3집·7집[1951~1955] 서지만 확인, 공개 본문 없음 · Internet Archive 미수록)
- **고친 뒤 (`summary`)**: 대한의원·조선총독부의원·경성의학전문학교 교장을 지낸 사토 고조(佐藤剛蔵)의 의학교육사 저서 서지 참조 항목이다. 1956년 5월 사토 선생 희수축하회 간행(123쪽, 도판 4매), 1980년 복각판, 2020년 5월 가나자와분포카쿠 『朝鮮総督府医院年報 : 附.「朝鮮医育史」別巻』(청구기호 EG231-M255) 복각 수록 및 초출 연재지(『朝鮮学報』 제1~3·7집, 1951~1955) 정보는 CiNii Books·NDL Search·CiNii Research 공개 서지 소개에서 가져온 것이다. 원문 미확인(열지 못함 — 시도한 길: CiNii Books BA42060614·BA60499799·BC08036655 서지 확인 · NDL 디지털컬렉션 단행본 미수록 · NDL Search·CiNii Research 공개 본문 PDF 없음 · Internet Archive 미수록). 위 서지 소개 외 책 본문 내용은 원서 본문과 맞대어 확인하지 못한 글자이다.
- **고치기 전 (`key_excerpt_or_fact`)**: 佐藤剛蔵 著『朝鮮医育史』(佐藤先生喜寿祝賀会, 1956.5, 123p・図版[4]枚; NCID: BA42060614 / 1980.11 複刻 NCID: BA60499799 / 2020.5 金沢文圃閣 別巻 복각 수록 NDL EG231-M255, NCID: BC08036655; 초출 『朝鮮学報』 1·2·3·7집, 1951~1955). 원문 열지 못함 — 시도한 길: CiNii Books · NDL 디지털컬렉션(0건) · NDL Search · CiNii Research(공개 본문 PDF 없음) · Internet Archive(미수록).
- **고친 뒤 (`key_excerpt_or_fact`)**: 佐藤剛蔵 著『朝鮮医育史』(佐藤先生喜寿祝賀会, 1956.5, 123p・図版[4]枚; NCID: BA42060614 / 1980.11 複刻 NCID: BA60499799 / 2020.5 金沢文圃閣 別巻 복각 수록 NDL EG231-M255, NCID: BC08036655; 초출 『朝鮮学報』 1·2·3·7집, 1951~1955) [출처 경로: CiNii Books·NDL Search·CiNii Research 공개 서지 소개 | 원문 미확인(열지 못함 — 시도한 길: CiNii Books · NDL 디지털컬렉션 0건 · NDL Search·CiNii Research 공개 본문 PDF 없음 · Internet Archive 미수록) — 서지 소개만 확인되었으며 원서 본문과 맞대어 확인하지 못한 글자]
- **고치기 전 (`CSV rights_and_usage`)**: 저작권 보호·도서관 서지 참조 (서지 정보와 사실 요약만 수록)
- **고친 뒤 (`CSV rights_and_usage`)**: 저작권 보호·도서관 서지 참조 (서지 정보와 사실 요약만 수록) | 원문 미확인(열지 못함 — 시도한 길: CiNii Books · NDL 디지털컬렉션 0건 · NDL Search·CiNii Research 공개 본문 PDF 없음 · Internet Archive 미수록)

### No. 97 (`jp_lit_tanaka_sokotsu_sensei`)
- **수정 파일**: `contents/japan/literature_essays/jp_lit_tanaka_sokotsu_sensei.md`, `contents/manifest_combined.json`, `contents/japan/manifest.json`, `contents/japan/literature_essays/index.json`, `contents/콘텐츠_전체목록.csv`(`rights_and_usage` 칸)
- **인용·서지 출처 경로 확인**: 서지 사항과 4부 목차는 CiNii Books(BA44001208) 및 NDL 디지털컬렉션(pid/2934951) 비로그인 공개 목차에서 가져왔고, 1945년 8월 16일 일기 일본어 인용문(「歴史に特筆大書さるべき一夜は…」)은 수집 때 웹 검색으로 확인한 2차 언론·연구 기사 인용에서 옮겨 적은 것(1961년 원서 본문 미열람)
- **고치기 전 (`summary`)**: 경성제국대학 의학부 위생학교실 강사·조교수(후일 히로시마대학 교수)를 지낸 다나카 마사시(田中正四)가 1961년 8월 곤고샤(金剛社, 253쪽)에서 간행한 수필·일기집 서지 참조 항목이다. NDL 디지털컬렉션(pid/2934951) 공개 목차에서 「第一部 瘦骨先生紙屑帖」(p.9), 「第二部 瘦骨先生日記帖―戦中戦後―」(p.69), 「第三部 暗黒大陸の点描―ニユーギニア調査隊に参加して―」(p.137), 「第四部 他人の見た瘦骨先生」(p.24...)의 4부 구성이 확인된다. (원문 열지 못함 — 시도한 길: CiNii Books BA44001208 · NDL 디지털컬렉션 pid/2934951 [개인·도서관 송신 한정, 공개 목차만 확인] · Internet Archive 0건 · Google Books API 429; 1945년 8월 16일 일기 문구는 2차 언론·연구 인용으로만 확인되며 원서 본문 미대조)
- **고친 뒤 (`summary`)**: 경성제국대학 의학부 위생학교실 강사·조교수(후일 히로시마대학 교수)를 지낸 다나카 마사시(田中正四)가 1961년 8월 곤고샤(金剛社, 253쪽)에서 간행한 수필·일기집 서지 참조 항목이다. 서지 정보와 4부 구성 목차(「第一部 瘦骨先生紙屑帖」 p.9, 「第二部 瘦骨先生日記帖―戦中戦後―」 p.69, 「第三部 暗黒大陸の点描―ニユーギニア調査隊に参加して―」 p.137, 「第四部 他人の見た瘦骨先生」 p.24...)는 CiNii Books(BA44001208) 및 NDL 디지털컬렉션(pid/2934951) 비로그인 공개 목차에서 가져왔으며, 아래 1945년 8월 16일 일기 인용문은 수집 때 웹 검색으로 확인한 2차 언론·연구 기사 인용에서 옮겨 적은 것이다. 원문 미확인(열지 못함 — 시도한 길: CiNii Books BA44001208 · NDL 디지털컬렉션 pid/2934951 개인·도서관 송신 한정[공개 목차만 확인] · Internet Archive 0건 · Google Books API 429). 위 1945년 8월 16일 일기 인용문은 2차 자료 전재이며 1961년 원서 본문과 맞대어 확인하지 못한 글자이다.
- **고치기 전 (`key_excerpt_or_fact`)**: 田中正四 著『痩骨先生紙屑帖』(金剛社, 1961.8, 253p; NCID: BA44001208 · NDL pid/2934951, 4부 구성 공개 목차 확인). [2차 인용 전재·원서 본문 미대조] 「歴史に特筆大書さるべき一夜は極めて平穏のうちに明けた。それは自分が想像したよりもはるかに静かなものであった。いつもの通り大学に出かける。街も極めて平穏である」(1945년 8월 16일 일기). 원문 열지 못함 — 시도한 길: CiNii Books · NDL 디지털컬렉션 pid/2934951(개인·도서관 송신 한정, 공개 목차만 확인) · Internet Archive(0건) · Google Books API(429).
- **고친 뒤 (`key_excerpt_or_fact`)**: 田中正四 著『痩骨先生紙屑帖』(金剛社, 1961.8, 253p; NCID: BA44001208 · NDL pid/2934951, 4부 구성 공개 목차 확인). 「歴史に特筆大書さるべき一夜は極めて平穏のうちに明けた。それは自分が想像したよりもはるかに静かなものであった。いつもの通り大学に出かける。街も極めて平穏である」(1945년 8월 16일 일기) [출처 경로: 서지·4부 목차는 CiNii Books 및 NDL pid/2934951 공개 목차, 일기 인용문은 수집 때 확인한 2차 언론·연구 기사 인용 전재 | 원문 미확인(열지 못함 — 시도한 길: CiNii Books · NDL 디지털컬렉션 pid/2934951 개인·도서관 송신 한정[공개 목차만 확인] · Internet Archive 0건 · Google Books API 429) — 위 일기 인용문은 1961년 원서 본문과 맞대어 확인하지 못한 글자]
- **고치기 전 (`CSV rights_and_usage`)**: 저작권 보호·도서관 서지 참조 (서지 정보와 학술·언론 공개 짧은 핵심 인용만 수록)
- **고친 뒤 (`CSV rights_and_usage`)**: 저작권 보호·도서관 서지 참조 (서지 정보와 학술·언론 공개 짧은 핵심 인용만 수록) | 원문 미확인(열지 못함 — 시도한 길: CiNii Books · NDL 디지털컬렉션 pid/2934951 개인·도서관 송신 한정 · Internet Archive 0건 · Google Books API 429)

### No. 98 (`jp_lit_kompeki_harukani_anniversary`)
- **수정 파일**: `contents/japan/literature_essays/jp_lit_kompeki_harukani_anniversary.md`, `contents/manifest_combined.json`, `contents/japan/manifest.json`, `contents/japan/literature_essays/index.json`, `contents/콘텐츠_전체목록.csv`(`rights_and_usage` 칸)
- **인용·서지 출처 경로 확인**: 서지 사항(782쪽·도판 28쪽·연보 pp.770-779·부록 대경성명세도)은 CiNii Books(BN01574204) 및 NDL 디지털컬렉션(pid/12110138) 공개 서지 소개에서 가져왔고, 교가 가사 「紺碧はるかに鶴舞ふ高麗野」는 다른 자료(본 목록 No.135 『京城帝国大学予科一覧』 NDL pid/1121475 48코마)에서 교차 확인한 글자이며, 본 창립기념지 본문은 미열람
- **고치기 전 (`summary`)**: 경성제국대학 동창회가 대학 창립 50주년을 맞아 1974년 10월 간행한 782쪽(도판 28쪽, 연보 pp.770-779, 부록 대경성명세도) 규모의 창립 기념지 서지 참조 항목이다. (원문 열지 못함 — 시도한 길: CiNii Books BN01574204 서지 확인 · NDL 디지털컬렉션 pid/12110138 [DOI 10.11501/12110138, 청구기호 FB22-359, 국립국회도서관 관내·도서관/개인 송신 한정으로 비로그인 본문 열람 불가] · Internet Archive 미수록; 단 서명 유래 교가 가사 '紺碧はるかに鶴舞ふ高麗野'는 no.135 NDL pid/1121475 48코마에서 교차 확인)
- **고친 뒤 (`summary`)**: 경성제국대학 동창회가 대학 창립 50주년을 맞아 1974년 10월 간행한 782쪽(도판 28쪽, 연보 pp.770-779, 부록 대경성명세도) 규모의 창립 기념지 서지 참조 항목이다. 서지 사항은 CiNii Books(BN01574204) 및 NDL 디지털컬렉션(pid/12110138) 공개 서지 소개에서 가져왔고, 서명 유래가 된 교가 가사 「紺碧はるかに鶴舞ふ高麗野」는 다른 자료(본 목록 No.135 『京城帝国大学予科一覧』 NDL pid/1121475 48코마)에서 확인한 글자이다. 원문 미확인(열지 못함 — 시도한 길: CiNii Books BN01574204 서지 확인 · NDL 디지털컬렉션 pid/12110138 관내·송신 한정 · Internet Archive 미수록). 위 서지 및 다른 자료 교차 가사 외 본 기념지 수기 본문은 1974년 원서 본문과 맞대어 확인하지 못한 글자이다.
- **고치기 전 (`key_excerpt_or_fact`)**: 京城帝国大学創立五十周年記念誌編集委員会 編『紺碧遥かに : 京城帝国大学創立五十周年記念誌』(京城帝国大学同窓会, 1974.10, 782p・図版28p・年譜 p770-779・付 大京城明細圖; NCID: BN01574204 · NDL DOI: 10.11501/12110138). 원문 열지 못함 — 시도한 길: CiNii Books · NDL 디지털컬렉션 pid/12110138(관내·송신 한정) · Internet Archive(미수록); 교가 가사 '紺碧はるかに鶴舞ふ高麗野'는 no.135 NDL pid/1121475에서 교차 확인.
- **고친 뒤 (`key_excerpt_or_fact`)**: 京城帝国大学創立五十周年記念誌編集委員会 編『紺碧遥かに : 京城帝国大学創立五十周年記念誌』(京城帝国大学同窓会, 1974.10, 782p・図版28p・年譜 p770-779・付 大京城明細圖; NCID: BN01574204 · NDL DOI: 10.11501/12110138). 교가 가사 「紺碧はるかに鶴舞ふ高麗野」 [출처 경로: 서지는 CiNii Books·NDL pid/12110138 공개 서지 소개, 교가 가사는 다른 자료(No.135 NDL pid/1121475 48코마)에서 교차 확인 | 원문 미확인(열지 못함 — 시도한 길: CiNii Books · NDL 디지털컬렉션 pid/12110138 관내·송신 한정 · Internet Archive 미수록) — 본 창립기념지 원문과 맞대어 확인하지 못한 글자]
- **고치기 전 (`CSV rights_and_usage`)**: 저작권 보호·도서관 서지 참조 (서지 정보와 사실 요약만 수록)
- **고친 뒤 (`CSV rights_and_usage`)**: 저작권 보호·도서관 서지 참조 (서지 정보와 사실 요약만 수록) | 원문 미확인(열지 못함 — 시도한 길: CiNii Books · NDL 디지털컬렉션 pid/12110138 관내·송신 한정 · Internet Archive 미수록)

### No. 102 (`jp_lit_nishizawa_shokuminchi_kenchiku`)
- **수정 파일**: `contents/japan/literature_essays/jp_lit_nishizawa_shokuminchi_kenchiku.md`, `contents/manifest_combined.json`, `contents/japan/manifest.json`, `contents/japan/literature_essays/index.json`, `contents/콘텐츠_전체목록.csv`(`rights_and_usage` 칸)
- **인용·서지 출처 경로 확인**: 서지 사항은 CiNii Books(BB06787263) 및 openBD API(ISBN 9784642057301) 공개 서지 소개에서, 장 제목 「学校・病院・図書館」·「植民地建築のその後」는 출판사 요시카와코분칸(吉川弘文館) 공개 도서 소개 목차에서 가져온 것이며, 단행본 본문은 미열람
- **고치기 전 (`summary`)**: 근대 동아시아 식민지 건축사 연구자 니시자와 야스히코(西澤泰彦)가 만주·조선·대만의 근대 건축물을 다룬 건축기행서(요시카와코분칸 역사문화라이브러리 330, 2011년 10월, 9·284쪽, ISBN 978-4-642-05730-1) 서지 참조 항목이다. 공개 목차상 「学校・病院・図書館」 및 「植民地建築のその後」 장 수록이 확인된다. (원문 열지 못함 — 시도한 길: CiNii Books BB06787263 · openBD API ISBN 9784642057301 서지 확인 · NDL 디지털컬렉션 0건 · 길천홍문관 웹·Internet Archive 본문 미수록; 본문 내 구 대한의원 본관 서술·답사 사진 수록 여부는 실물 도서 열람 전 미확인)
- **고친 뒤 (`summary`)**: 근대 동아시아 식민지 건축사 연구자 니시자와 야스히코(西澤泰彦)가 만주·조선·대만의 근대 건축물을 다룬 건축기행서(요시카와코분칸 역사문화라이브러리 330, 2011년 10월, 9·284쪽, ISBN 978-4-642-05730-1) 서지 참조 항목이다. 서지 사항은 CiNii Books(BB06787263)·openBD API 공개 서지 소개에서, 장 제목 「学校・病院・図書館」·「植民地建築のその後」는 출판사 요시카와코분칸 공개 도서 소개 목차에서 가져온 것이다. 원문 미확인(열지 못함 — 시도한 길: CiNii Books BB06787263 · openBD API ISBN 9784642057301 서지 확인 · NDL 디지털컬렉션 0건 · 길천홍문관 웹·Internet Archive 본문 미수록). 공개 서지·장 제목 외 본문 내 구 대한의원 본관 서술·답사 사진 수록 여부는 원서 본문과 맞대어 확인하지 못한 글자이다.
- **고치기 전 (`key_excerpt_or_fact`)**: 西澤泰彦 著『植民地建築紀行 : 満洲・朝鮮・台湾を歩く』(吉川弘文館, 歴史文化ライブラリー 330, 2011.10, 9・284p, ISBN 978-4-642-05730-1; NCID: BB06787263). 공개 목차 장 제목 「学校・病院・図書館」·「植民地建築のその後」 확인. 원문 열지 못함 — 시도한 길: CiNii Books · openBD API(서지만 확인) · NDL 디지털컬렉션(0건) · 길천홍문관 웹·Internet Archive(본문 미수록); 본문 내 구 대한의원 본관 서술·답사 사진 수록 여부는 실물 열람 전 미확인.
- **고친 뒤 (`key_excerpt_or_fact`)**: 西澤泰彦 著『植民地建築紀行 : 満洲・朝鮮・台湾を歩く』(吉川弘文館, 歴史文化ライブラリー 330, 2011.10, 9・284p, ISBN 978-4-642-05730-1; NCID: BB06787263). 장 제목 「学校・病院・図書館」·「植民地建築のその後」 [출처 경로: CiNii Books·openBD API 공개 서지 소개 및 출판사 요시카와코분칸 공개 도서 목차 | 원문 미확인(열지 못함 — 시도한 길: CiNii Books · openBD API 서지만 확인 · NDL 디지털컬렉션 0건 · 길천홍문관 웹·Internet Archive 본문 미수록) — 본문 내 구 대한의원 본관 서술·답사 사진 수록 여부는 원서 본문과 맞대어 확인하지 못한 글자]
- **고치기 전 (`CSV rights_and_usage`)**: 저작권 보호·도서관 서지 참조 (서지 정보와 사실 요약만 수록)
- **고친 뒤 (`CSV rights_and_usage`)**: 저작권 보호·도서관 서지 참조 (서지 정보와 사실 요약만 수록) | 원문 미확인(열지 못함 — 시도한 길: CiNii Books · openBD API 서지만 확인 · NDL 디지털컬렉션 0건 · 길천홍문관 웹·Internet Archive 본문 미수록)

### `contents/manifest_combined.json` `verificationStatus` 갱신
- **고치기 전**: `REVERIFIED_2026-12-17_ALL_252 (원문 대조 재검증 전체 252행 F1 반영 완료 | 판정1: 있음·같음 211, 있으나 서지가 다름 37, 열지 못함 0, 위키 출처—열지 않음 4(234·238·239·240번 비위키 1차 기관 기록으로 출처·인용 교체) [V1~V5 원판정 211/36/1/4에서 157번 공개 서지 확보 반영] | 판정2: 글자 그대로 있음 140, 뜻은 같으나 글자가 다름 83, 원문에 없음 19, 열지 못함 6(32·95·96·97·98·102번), 위키 출처—열지 않음 4(비위키 대체 기록 반영) [V1~V5 원판정 140/82/19/7/4에서 157번 확인 반영] | F1 수정 반영: 134/134건 [1~198행 102/102건 + 199~252행 32/32건])`
- **고친 뒤**: `REVERIFIED_2026-12-17_ALL_252 (원문 대조 재검증 전체 252행 F1 반영 완료 | 판정1: 있음·같음 211, 있으나 서지가 다름 37, 열지 못함 0, 위키 출처—열지 않음 4(234·238·239·240번 비위키 1차 기관 기록으로 출처·인용 교체 및 238번 JP·239·240번 KR 권역 이관) [V1~V5 원판정 211/36/1/4에서 157번 공개 서지 확보 반영] | 판정2: 글자 그대로 있음 140, 뜻은 같으나 글자가 다름 83, 원문에 없음 19, 인용 판정 열지 못함 6건(32·95·96·97·98·102번), 위키 출처—열지 않음 4(비위키 대체 기록 반영) [V1~V5 원판정 140/82/19/7/4에서 157번 확인 반영] | F1 수정 반영: 134/134건 [1~198행 102/102건 + 199~252행 32/32건])`

## 3. 241·242·249·251·252번 `era_ids`·`target_building_ids` 원문 기준 정리 및 집계 재산출

### No. 241 (`en_west_bowman_1915_korean_medicine`)
- **수정 파일**: `contents/manifest_combined.json`, `contents/english/manifest.json`, `contents/english/english_catalog.csv`, `contents/콘텐츠_전체목록.csv`, `contents/콘텐츠_전체목록.md`
- **고치기 전**: `era_ids=[0, 2]`, `target_building_ids=[]`, `target_building_names=''`
- **고친 뒤**: `era_ids=[]`, `target_building_ids=[]`, `target_building_names=''`
- **근거**: 전문(pp. 1-34)에 대한의원·총독부의원·영희전·경모궁·함춘원·연건동 관련 대목 0건(한국 전통의학 및 세브란스의전만 서술)이므로 시대·건물 집계 제외

### No. 242 (`en_west_chapin_1951_palaces_in_seoul`)
- **수정 파일**: `contents/manifest_combined.json`, `contents/english/manifest.json`, `contents/english/english_catalog.csv`, `contents/콘텐츠_전체목록.csv`, `contents/콘텐츠_전체목록.md`
- **고치기 전**: `era_ids=[0, 3]`, `target_building_ids=[]`, `target_building_names=''`
- **고친 뒤**: `era_ids=[]`, `target_building_ids=[]`, `target_building_names=''`
- **근거**: 전문(pp. 3-50)에 대한의원·총독부의원·영희전·경모궁·함춘원·연건동 관련 대목 0건(5대 궁궐 및 화가 노수현 소속 서울대 언급 1건만 존재)이므로 시대·건물 집계 제외

### No. 249 (`en_west_clark_1989_seoul_1937`)
- **수정 파일**: `contents/manifest_combined.json`, `contents/english/manifest.json`, `contents/english/english_catalog.csv`, `contents/콘텐츠_전체목록.csv`, `contents/콘텐츠_전체목록.md`
- **고치기 전**: `era_ids=[3]`, `target_building_ids=['keijo_univ_law_lit']`, `target_building_names='경성제국대학 법문학부 · 중앙도서관 (帝國大學, 1928~1931)'`
- **고친 뒤**: `era_ids=[3]`, `target_building_ids=[]`, `target_building_names=''`
- **근거**: p. 21에 1937년 'Keijo Imperial University' 언급 1건만 있어 3기(경성제대기)는 유지하되, 법문학부·중앙도서관(`keijo_univ_law_lit`) 등 특정 건물 지칭이 없으므로 `target_building_ids` 비움

### No. 251 (`en_west_kendall_2017_changgyeonggung`)
- **수정 파일**: `contents/manifest_combined.json`, `contents/english/manifest.json`, `contents/english/english_catalog.csv`, `contents/콘텐츠_전체목록.csv`, `contents/콘텐츠_전체목록.md`
- **고치기 전**: `era_ids=[0, 2, 3, 5]`, `target_building_ids=['hamchunmun', 'yonghuijeon_main']`, `target_building_names='함춘문 (경모궁지 정문); 영희전 정전 (永禧殿, 구 경모궁 북측 능선)'`
- **고친 뒤**: `era_ids=[0, 5]`, `target_building_ids=['hamchunmun']`, `target_building_names='함춘문 (경모궁지 정문)'`
- **근거**: pp. 15-16에 1777년 정조의 경모궁(0기)과 현대 문화재청·서울시의 경모궁 복원 계획(5기) 2건만 언급되고 2기·3기 및 영희전(`yonghuijeon_main`) 대목은 없으므로 `era_ids=[0, 5]`, 경모궁지 정문 앵커 `hamchunmun`만 유지

### No. 252 (`en_west_kornegay_2019_daegu_hospital`)
- **수정 파일**: `contents/manifest_combined.json`, `contents/english/manifest.json`, `contents/english/english_catalog.csv`, `contents/콘텐츠_전체목록.csv`, `contents/콘텐츠_전체목록.md`
- **고치기 전**: `era_ids=[1]`, `target_building_ids=[]`, `target_building_names=''`
- **고친 뒤**: `era_ids=[]`, `target_building_ids=[]`, `target_building_names=''`
- **근거**: 전문(pp. 69-83)에 대한의원·총독부의원·영희전·경모궁·함춘원·연건동 관련 대목 0건(대구 장로회 선교병원 및 세브란스 비교 사례만 서술)이므로 시대·건물 집계 제외

## 4. 집계 재산출 전·후 비교 (`contents/manifest_combined.json` 기준)

- **권역별 건수 (`byOriginRegion`)**: `{'KR': 102, 'JP': 118, 'EN': 32}` → `{'KR': 104, 'JP': 119, 'EN': 29}` (합계 252건 유지)
- **하위 매니페스트 건수**: `contents/manifest.json` 102→104건 · `contents/japan/manifest.json` 118→119건 · `contents/english/manifest.json` 32→29건 · `contents/english/english_catalog.csv` 32→29건
- **시대별 건수 (`byEra`)**: `{'0': 15, '1': 59, '2': 101, '3': 142, '4': 18, '5': 22}` → `{'0': 13, '1': 58, '2': 99, '3': 140, '4': 18, '5': 22}`
- **연계 3D 건물 수 (`uniqueTargetBuildings`)**: `56` → `56`
## 5. 최종 검증 명령 실행 결과 (2026-12-17)

```text
[PASS] 1. Regional counts match everywhere: KR=104, JP=119, EN=29 (total=252); EN manifest/csv/README=29; MD 9.7 note present.
[PASS] 2. Row  32 (news_maeil_191807_nurse_iso): card=contents/newspaper_articles/news_maeil_191807_nurse_iso.md(L11,L14,L29,L30) | manifest_combined/sub_manifest(summary,key_excerpt_or_fact,rights_and_usage) | CSV(row 32 rights_and_usage)
[PASS] 2. Row  95 (jp_lit_shiga_arusaikingakusha): card=contents/japan/literature_essays/jp_lit_shiga_arusaikingakusha.md(L12,L15,L30,L31) | manifest_combined/sub_manifest(summary,key_excerpt_or_fact,rights_and_usage) | CSV(row 95 rights_and_usage)
[PASS] 2. Row  96 (jp_lit_sato_chosen_iikushi): card=contents/japan/literature_essays/jp_lit_sato_chosen_iikushi.md(L12,L15,L30,L31) | manifest_combined/sub_manifest(summary,key_excerpt_or_fact,rights_and_usage) | CSV(row 96 rights_and_usage)
[PASS] 2. Row  97 (jp_lit_tanaka_sokotsu_sensei): card=contents/japan/literature_essays/jp_lit_tanaka_sokotsu_sensei.md(L12,L15,L29,L30) | manifest_combined/sub_manifest(summary,key_excerpt_or_fact,rights_and_usage) | CSV(row 97 rights_and_usage)
[PASS] 2. Row  98 (jp_lit_kompeki_harukani_anniversary): card=contents/japan/literature_essays/jp_lit_kompeki_harukani_anniversary.md(L12,L15,L30,L31) | manifest_combined/sub_manifest(summary,key_excerpt_or_fact,rights_and_usage) | CSV(row 98 rights_and_usage)
[PASS] 2. Row 102 (jp_lit_nishizawa_shokuminchi_kenchiku): card=contents/japan/literature_essays/jp_lit_nishizawa_shokuminchi_kenchiku.md(L12,L15,L28,L29) | manifest_combined/sub_manifest(summary,key_excerpt_or_fact,rights_and_usage) | CSV(row 102 rights_and_usage)
[PASS] 3. Rows 241/242/249/251/252 cleaned & MD 1.3/1.4 match manifest_combined: byEra={'0': 13, '1': 58, '2': 99, '3': 140, '4': 18, '5': 22}, uniqueTargetBuildings=56
[PASS] 4. Integrity: CSV=252, totalItems=252, uniqueSourceUrls=252, missing_cards=0, local_media_files=65(missing=0), wiki_hits=0, stale_README_hits=0.
```
