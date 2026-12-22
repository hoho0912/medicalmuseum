# F1 사후 보정 보고서 (`F1_fix2.md`)

- **작업 일시**: 2026-12-17
- **보정 범위**:
  1. **238·239·240번 위키 잔존 칸 정비**: `media_format_or_resolution`("English Wikipedia (CC BY-SA 4.0)"), `korean_research_status`·`english_subcategory`("english_wikipedia_partial"), `author_origin`("English Wikipedia community"), `rights_and_usage`, `english/manifest.json` `counts_by_category` 및 본문 메타 괄호 문구에서 `wikipedia`·`위키백과`·`나무위키` 잔존 글자 전량 제거·정비.
  2. **174번(및 연계 언급 187·194번) 근거 없는 '1909년 11월 제2회 졸업' 문장 삭제**: 폴더 전체(`contents/` 및 `report3_text.txt`)를 검색했으나 `대한의원 부속의학교 제2회 졸업 = 1909년 11월`을 글자 그대로 밝힌 다른 행 원문이 없어 해당 문장과 재임기간 추론 문구를 삭제함. 사진 1:1 직접 판독 사실(`大韓醫院附屬醫學校` 현판, `明治四十四年十一月 第二回卒業式` 연필 수기, 31명[10+11+10])은 그대로 유지함.
  3. **134건 전수 대조에서 검출된 원문 근거 미첨부 새 사실 문장 정비**: 2·4·18·25·27·155·174·187·194·234·238·239·240번 총 **13개 행**의 미근거 문장·추정 연도·오역(`임시위원건축국`→`임시의원건축국`)을 삭제·정정함.

## 처리한 행별 상세 내역 (총 13개 행)

### No. 2 (`fig_emperor_gojong`)
- **수정한 파일**: `contents/real_figures/fig_emperor_gojong.md`, `contents/manifest_combined.json`, `contents/manifest.json`, `contents/real_figures/index.json`, `contents/콘텐츠_전체목록.csv`
- **뺀 글자·문장**:
  - `date_or_period의 '반포일 1907-03-10은 no.29 황성신문 참조' (no.29 황성신문 원문은 1907-03-29 1면 1단 게재이며 3월 10일 미기재)`
- **고치기 전 → 고친 뒤**:
  - `date_or_period`
    - 전: 1907년 3월 착공 ~ 1908년 5월 준공 (칙령 제9호 대한의원 설립; 반포일 1907-03-10은 no.29 황성신문 참조)
    - 후: 1907년 3월 착공 ~ 1908년 5월 준공 (칙령 제9호 대한의원 설립)
  - `summary`
    - 전: 한국민족문화대백과사전 「구 대한의원 본관」(E0005688)에 따르면 1907년 대한제국 정부가 칙령 제9호에 의하여 의정부 직속으로 대한의원을 설립하면서, 당시 창경궁의 외원이던 함춘원(含春苑)의 마두산(馬頭山) 언덕에 본관을 지었다. 탁지부의 일본인 기술자 설계로 대지면적 13만 4,970㎡(4만 9백여 평) 위에 1907년 3월 착공해 이듬해 5월 준공했으며, 축조 당시에는 병동과 부검실, 의학교 등이 함께 지어졌으나 현재는 본관 건물만 남아 있다. (참고: 칙령 제9호 대한의원관제 원문 및 반포 경위는 별도 항목 no.29 황성신문 CNTS-00093801077 참조)
    - 후: 한국민족문화대백과사전 「구 대한의원 본관」(E0005688)에 따르면 1907년 대한제국 정부가 칙령 제9호에 의하여 의정부 직속으로 대한의원을 설립하면서, 당시 창경궁의 외원이던 함춘원(含春苑)의 마두산(馬頭山) 언덕에 본관을 지었다. 탁지부의 일본인 기술자 설계로 대지면적 13만 4,970㎡(4만 9백여 평) 위에 1907년 3월 착공해 이듬해 5월 준공했으며, 축조 당시에는 병동과 부검실, 의학교 등이 함께 지어졌으나 현재는 본관 건물만 남아 있다. (참고: 칙령 제9호 대한의원관제 원문은 별도 항목 no.29 황성신문 1907-03-29 1면 1단 CNTS-00093801077 수록)

### No. 4 (`fig_yabashi_kenkichi`)
- **수정한 파일**: `contents/real_figures/fig_yabashi_kenkichi.md`, `contents/manifest_combined.json`, `contents/manifest.json`, `contents/real_figures/index.json`
- **뺀 글자·문장**:
  - `(참고: 붉은 벽돌·화강암·네오바로크풍 시계탑 입면 양식은 문화재청 실측조사보고서 2002 등 병행 확인) (원문 글자·쪽수 미첨부 문장 삭제)`
- **고치기 전 → 고친 뒤**:
  - `summary`
    - 전: 야바시 켄키치(矢橋賢吉)는 일본 대장성 대신관방 영선과기사 겸 대장성 임시건축부 제1과장으로 재직하면서, 대한제국 탁지부 건축소 촉탁의 지위를 갖고 1906년 '대한의원 부지지균공사'와 1907년 대한의원 본관·병실·부속 공사의 감독관 역할을 맡은 기술 관료로 분석된다(이규철, 2016). (참고: 붉은 벽돌·화강암·네오바로크풍 시계탑 입면 양식은 문화재청 실측조사보고서 2002 등 병행 확인)
    - 후: 야바시 켄키치(矢橋賢吉)는 일본 대장성 대신관방 영선과기사 겸 대장성 임시건축부 제1과장으로 재직하면서, 대한제국 탁지부 건축소 촉탁의 지위를 갖고 1906년 '대한의원 부지지균공사'와 1907년 대한의원 본관·병실·부속 공사의 감독관 역할을 맡은 기술 관료로 분석된다(이규철, 2016).

### No. 18 (`story_ggc_hospital_expansion`)
- **수정한 파일**: `contents/historical_stories/story_ggc_hospital_expansion.md`, `contents/manifest_combined.json`, `contents/manifest.json`, `contents/historical_stories/index.json`
- **뺀 글자·문장**:
  - `(참고: 영희전 부지 편입·간호부기숙사 12월 준공·정신병과 4월 신설 세부 월일은 문화재청 《대한의원본관 실측조사보고서》 2002 교차 출처 기준) (원문 글자·쪽수 미첨부 문장 삭제)`
- **고치기 전 → 고친 뒤**:
  - `summary`
    - 전: 국가기록원 주제별 해제 「대한의원, 총독부의원」(flag=2)에 따르면, 대한의원은 1910년 9월 30일 조선총독부의원으로 개편되었다. 1911년에는 치과가 신설되고 3월에 본관 양측의 좌우 날개채가 증축되었으며 같은 해 간호부기숙사(看護婦寄宿舍)가 신축되었고, 1913년에는 정신병과가 개설되었다. 1926년 말 조선총독부의원은 부지 55,400평, 건평 6,120평 규모에 이르렀으며, 현재 국가기록원에는 대한의원(1907.03~1910.09) 107매와 조선총독부의원(1910.09~1928.05) 235매 등 총 342매의 도면이 소장되어 있다. (참고: 영희전 부지 편입·간호부기숙사 12월 준공·정신병과 4월 신설 세부 월일은 문화재청 《대한의원본관 실측조사보고서》 2002 교차 출처 기준)
    - 후: 국가기록원 주제별 해제 「대한의원, 총독부의원」(flag=2)에 따르면, 대한의원은 1910년 9월 30일 조선총독부의원으로 개편되었다. 1911년에는 치과가 신설되고 3월에 본관 양측의 좌우 날개채가 증축되었으며 같은 해 간호부기숙사(看護婦寄宿舍)가 신축되었고, 1913년에는 정신병과가 개설되었다. 1926년 말 조선총독부의원은 부지 55,400평, 건평 6,120평 규모에 이르렀으며, 현재 국가기록원에는 대한의원(1907.03~1910.09) 107매와 조선총독부의원(1910.09~1928.05) 235매 등 총 342매의 도면이 소장되어 있다.

### No. 25 (`story_1978_main_hospital_modernization`)
- **수정한 파일**: `contents/historical_stories/story_1978_main_hospital_modernization.md`, `contents/manifest_combined.json`, `contents/manifest.json`, `contents/historical_stories/index.json`
- **뺀 글자·문장**:
  - `(참고: 1978년 7월 15일 특수법인 출범 및 서쪽 날개채 1979~1980년 철거는 별도 출처 13번 특수법인 페이지 및 문화재청 《대한의원본관 실측조사보고서》 2002 참조) (원문 글자·쪽수 미첨부 문장 삭제)`
- **고치기 전 → 고친 뒤**:
  - `summary`
    - 전: 서울대학교병원 의학역사문화원 「병원 역사 35장면」 14번(cid=10580)에 따르면, 1978년 연건동 캠퍼스에 지하 1층·지상 13층, 1,056병상의 입원 진료시설과 2천여 명의 외래환자 수용 능력을 갖춘 신축 병원이 완공되었으며, 1979년 2월 5일 새 병원에서 외래진료를 개시하였다. (참고: 1978년 7월 15일 특수법인 출범 및 서쪽 날개채 1979~1980년 철거는 별도 출처 13번 특수법인 페이지 및 문화재청 《대한의원본관 실측조사보고서》 2002 참조)
    - 후: 서울대학교병원 의학역사문화원 「병원 역사 35장면」 14번(cid=10580)에 따르면, 1978년 연건동 캠퍼스에 지하 1층·지상 13층, 1,056병상의 입원 진료시설과 2천여 명의 외래환자 수용 능력을 갖춘 신축 병원이 완공되었으며, 1979년 2월 5일 새 병원에서 외래진료를 개시하였다.

### No. 27 (`story_ward1_archaeological_site`)
- **수정한 파일**: `contents/historical_stories/story_ward1_archaeological_site.md`, `contents/manifest_combined.json`, `contents/manifest.json`, `contents/historical_stories/index.json`, `contents/콘텐츠_전체목록.csv`, `contents/콘텐츠_전체목록.md`
- **뺀 글자·문장**:
  - `date_or_period의 '1976년 사적 지정' (해당 KHS 원문 발췌 미수록)`
  - `(참고: 좌우 2열 6동+격리병동 1동 파빌리온 배치 도면은 별도 출처 no.18 국가기록원 해제 참조) (no.18 원문 발췌에도 미수록)`
- **고치기 전 → 고친 뒤**:
  - `date_or_period`
    - 전: 1908년 준공 / 1976년 사적 지정
    - 후: 1908년 준공 (사적 제248호 서울 대한의원)
  - `summary`
    - 전: 국가유산청 국가유산 디지털 서비스 「서울 대한의원」(사적 제248호) 해설에 따르면, 대한의원은 처음 축조 당시 본관과 함께 병동과 부검실, 의학교가 지어졌으나 현재는 본관 건물만 남아 있다. (참고: 좌우 2열 6동+격리병동 1동 파빌리온 배치 도면은 별도 출처 no.18 국가기록원 해제 참조)
    - 후: 국가유산청 국가유산 디지털 서비스 「서울 대한의원」(사적 제248호) 해설에 따르면, 대한의원은 처음 축조 당시 본관과 함께 병동과 부검실, 의학교가 지어졌으나 현재는 본관 건물만 남아 있다.

### No. 155 (`jp_media_postcard_nichibun_470147_frontal_scaffold`)
- **수정한 파일**: `contents/japan/media/jp_media_postcard_nichibun_470147_frontal_scaffold.md`, `contents/manifest_combined.json`, `contents/japan/manifest.json`, `contents/japan/media/index.json`, `contents/콘텐츠_전체목록.csv`, `contents/콘텐츠_전체목록.md`
- **뺀 글자·문장**:
  - `date_or_period의 '1910년~1911년경 추정 (조선총독부의원 개칭 직후·좌우 날개채 증축 이전)' (원 서지·엽서 연대 미기재)`
- **고치기 전 → 고친 뒤**:
  - `date_or_period`
    - 전: 1910년~1911년경 추정 (조선총독부의원 개칭 직후·좌우 날개채 증축 이전)
    - 후: 연대 미기재 (일문연 CHO 47-O-147; 엽서 인쇄 京城總督府醫院)

### No. 174 (`kr_media_hangeul_18933_1908_album`)
- **수정한 파일**: `contents/media/kr_media_hangeul_18933_1908_album.md`, `contents/manifest_combined.json`, `contents/manifest.json`, `contents/media/index.json`
- **뺀 글자·문장**:
  - `단 역사상 대한의원 부속의학교 제2회 졸업은 1909년 11월이며 현판·재임자 '院長 菊池常三郎'·'副院長 高階經本'·'池學監'과 연도 차이 병기`
  - `(※ 연필 수기는 `明治四十四年十一月`[1911.11]이나 현판 `大韓醫院附屬醫學校` 및 재임자 기준 실제 제2회 졸업은 1909.11로 연도 차이 별기)`
  - `(※ 연필 수기는 `明治四十四年十一月`[1911.11]이나 건물 현판 `大韓醫院附屬醫學校`와 참석자 재임 기간은 1909.11 제2회 졸업 시기와 일치해 사후 기입 연도 착오 가능성 병기)`
  - `(실제 제2회 졸업 1909.11과 연도 차이 별기)`
  - `1908~1909 대한의원 첫 졸업생과 운동회`
- **고치기 전 → 고친 뒤**:
  - `summary`
    - 전: 국립한글박물관 소장 실물 사진첩(한구 18933, e뮤지엄 PS0100203400601893300000, 공공누리 제1유형) 중 대한의원 관련 핵심 3개 펼침면입니다. 2번 펼침면에는 1908년 동쪽 날개채 건립 이전 본관 동측 박공벽(4+3창)과 경사로를 예각으로 담은 SE→NW 급사각 사진이, 3번 펼침면에는 1908년 6월(明治四十一年六月) 낙산 대한의원 운동회 사진이, 4번 펼침면에는 현판 '大韓醫院附屬醫學校'가 걸린 건물 현관 앞에서 촬영한 3줄 31명(뒷줄 10·가운데줄 11·앞줄 10) 단체사진(우측 여백 수기 '明治四十四年十一月 第二回卒業式'; 단 역사상 대한의원 부속의학교 제2회 졸업은 1909년 11월이며 현판·재임자 '院長 菊池常三郎'·'副院長 高階經本'·'池學監'과 연도 차이 병기)이 원본 화질로 수록되어 있습니다.
    - 후: 국립한글박물관 소장 실물 사진첩(한구 18933, e뮤지엄 PS0100203400601893300000, 공공누리 제1유형) 중 대한의원 관련 핵심 3개 펼침면입니다. 2번 펼침면에는 1908년 동쪽 날개채 건립 이전 본관 동측 박공벽(4+3창)과 경사로를 예각으로 담은 SE→NW 급사각 사진이, 3번 펼침면에는 1908년 6월(明治四十一年六月) 낙산 대한의원 운동회 사진이, 4번 펼침면에는 현판 '大韓醫院附屬醫學校'가 걸린 건물 현관 앞에서 촬영한 3줄 31명(뒷줄 10·가운데줄 11·앞줄 10) 단체사진(우측 여백 수기 '明治四十四年十一月 第二回卒業式' 및 '池學監'·'院長 菊池常三郎'·'副院長 高階經本' 등 명단)이 원본 화질로 수록되어 있습니다.
  - `visual_description`
    - 전: 공공누리 제1유형 고해상도 스캔 3개 펼침면(각 3000×2100 px)을 모두 로컬 저장했습니다. / - **대표 면 (`kr_media_hangeul_18933_1908_album.jpg`, 2번 펼침면)**: 본관 동측 박공벽(4+3창)과 경사로가 가림 없이 노출된 1908년 급사각 사진(`京城大韓醫院`)이 수록되어 있습니다. / - **3번 펼침면 (`kr_media_hangeul_18933_1908_album_p3_sports.jpg`)**: 좌측 면에 사진 3매(상단 좌 `秘苑觀覽` 정자 앞 일행 단체사진, 상단 우 `明治三十九年十一月十九日大韓赤十字病院 / 思ヒ出多キ今ハ昔` 은화 열화 사진, 하단 `明治四十一年六月 駱山 / 大韓醫院運動會 / 大關 天野` 천막·관중 앞 씨름·스모 시합 장면)가 붙어 있고, 우측 면에는 건물 회랑 앞 군복 차림 대규모 단체사진(하단 먹글씨 주기 `明治四十四年九月於龍山 / 韓國軍醫會總會` 및 참석자 직위·성명 7줄)이 붙어 있습니다. / - **4번 펼침면 (`kr_media_hangeul_18933_1908_album_p4_grad.jpg`)**: 좌측 면에 `大韓醫院附屬醫學校` 현판이 걸린 건물 현관 앞 3줄 31명(뒷줄 10명·가운데줄 11명·앞줄 10명, 1:1 원본 직접 계수) 단체사진과 우측 여백 연필 주기(`明治四十四年十一月 第二回卒業式` 및 `池學監`·`院長 菊池常三郎`·`副院長 高階經本` 등 참석자 명단)가 수록되어 있습니다(※ 연필 수기는 `明治四十四年十一月`[1911.11]이나 건물 현판 `大韓醫院附屬醫學校`와 참석자 재임 기간은 1909.11 제2회 졸업 시기와 일치해 사후 기입 연도 착오 가능성 병기). 우측 면에는 붉은 벽돌 건물 앞 군복 차림 단체사진(좌측 먹글씨 주기 `出征前 / 明治三十七年十月 歩兵第三聯隊ニ於テ 見習醫官一同`)이 붙어 있습니다.
    - 후: 공공누리 제1유형 고해상도 스캔 3개 펼침면(각 3000×2100 px)을 모두 로컬 저장했습니다. / - **대표 면 (`kr_media_hangeul_18933_1908_album.jpg`, 2번 펼침면)**: 본관 동측 박공벽(4+3창)과 경사로가 가림 없이 노출된 1908년 급사각 사진(`京城大韓醫院`)이 수록되어 있습니다. / - **3번 펼침면 (`kr_media_hangeul_18933_1908_album_p3_sports.jpg`)**: 좌측 면에 사진 3매(상단 좌 `秘苑觀覽` 정자 앞 일행 단체사진, 상단 우 `明治三十九年十一月十九日大韓赤十字病院 / 思ヒ出多キ今ハ昔` 은화 열화 사진, 하단 `明治四十一年六月 駱山 / 大韓醫院運動會 / 大關 天野` 천막·관중 앞 씨름·스모 시합 장면)가 붙어 있고, 우측 면에는 건물 회랑 앞 군복 차림 대규모 단체사진(하단 먹글씨 주기 `明治四十四年九月於龍山 / 韓國軍醫會總會` 및 참석자 직위·성명 7줄)이 붙어 있습니다. / - **4번 펼침면 (`kr_media_hangeul_18933_1908_album_p4_grad.jpg`)**: 좌측 면에 `大韓醫院附屬醫學校` 현판이 걸린 건물 현관 앞 3줄 31명(뒷줄 10명·가운데줄 11명·앞줄 10명, 1:1 원본 직접 계수) 단체사진과 우측 여백 연필 주기(`明治四十四年十一月 第二回卒業式` 및 `池學監`·`院長 菊池常三郎`·`副院長 高階經本` 등 참석자 명단)가 수록되어 있습니다. 우측 면에는 붉은 벽돌 건물 앞 군복 차림 단체사진(좌측 먹글씨 주기 `出征前 / 明治三十七年十月 歩兵第三聯隊ニ於テ 見習醫官一同`)이 붙어 있습니다.
  - `key_excerpt_or_fact`
    - 전: 국립한글박물관 한구 18933 (공공누리 제1유형, 1:1 원본 판독): ① 2번 펼침면 「京城大韓醫院」 1908 본관 동측면 급사각, ② 3번 펼침면 「明治四十一年六月 駱山 大韓醫院運動會」, ③ 4번 펼침면 현판 「大韓醫院附屬醫學校」 현관 앞 31명(10+11+10) 단체사진 및 우측 여백 수기 「明治四十四年十一月 第二回卒業式」(실제 제2회 졸업 1909.11과 연도 차이 별기)
    - 후: 국립한글박물관 한구 18933 (공공누리 제1유형, 1:1 원본 판독): ① 2번 펼침면 「京城大韓醫院」 1908 본관 동측면 급사각, ② 3번 펼침면 「明治四十一年六月 駱山 大韓醫院運動會」, ③ 4번 펼침면 현판 「大韓醫院附屬醫學校」 현관 앞 31명(10+11+10) 단체사진 및 우측 여백 수기 「明治四十四年十一月 第二回卒業式」
  - `cultural_content_application`
    - 전: 공공누리 제1유형(상업·변경 자유이용) 3개 펼침면 전체 로컬 저장. 1기 본관 동측면(날개채 증축 전) 3D 검증 및 유튜브 '1908~1909 대한의원 첫 졸업생과 운동회' 씬에 즉시 2차 가공 가능.
    - 후: 공공누리 제1유형(상업·변경 자유이용) 3개 펼침면 전체 로컬 저장. 1기 본관 동측면(날개채 증축 전) 3D 검증 및 '대한의원 동측면·낙산 운동회·부속의학교 제2회 졸업식' 씬에 즉시 2차 가공 가능.

### No. 187 (`kr_media_mmspec_1929_keijo_grad_group`)
- **수정한 파일**: `contents/media/kr_media_mmspec_1929_keijo_grad_group.md`, `contents/manifest_combined.json`, `contents/manifest.json`, `contents/media/index.json`
- **뺀 글자·문장**:
  - `1909년 대한의원 부속의학교 제2회 졸업사진(한구 18933)에서 20년 뒤인 (1909년 근거 미확인 문구 삭제)`
- **고치기 전 → 고친 뒤**:
  - `storytelling_hook`
    - 전: 1909년 대한의원 부속의학교 제2회 졸업사진(한구 18933)에서 20년 뒤인 1929년 경성의전 졸업사진으로 이어지는 연건동 의학교육 계보를 인물 사진으로 연결합니다.
    - 후: 대한의원 부속의학교 제2회 졸업사진(한구 18933)에서 이어지는 1929년 경성의전 졸업사진으로 연건동 의학교육 계보를 인물 사진으로 연결합니다.

### No. 194 (`kr_media_snuh_1959_intern1_portico`)
- **수정한 파일**: `contents/media/kr_media_snuh_1959_intern1_portico.md`, `contents/manifest_combined.json`, `contents/manifest.json`, `contents/media/index.json`, `contents/콘텐츠_전체목록.csv`
- **뺀 글자·문장**:
  - `1909년 부속의학교 졸업사진과 정확히 50년 간격을 이루는 본관 현관 수료 기념사진`
  - `1909년 부속의학교 졸업식에서 50년 뒤인`
  - `1909년 한구 18933(제2회 졸업) 대 1959년 cid=10664(제1회 인턴 수료) 50년 간격`
  - `1909년·1946년 사진과 시계열 비교 (1909년 및 본관 현관 오인 전제 삭제)`
- **고치기 전 → 고친 뒤**:
  - `korean_research_status`
    - 전: rarely_cited_in_kr (1909년 부속의학교 졸업사진과 정확히 50년 간격을 이루는 본관 현관 수료 기념사진)
    - 후: rarely_cited_in_kr (1959년 대한민국 제1회 인턴 수료 기념 본관 현관 단체사진)
  - `storytelling_hook`
    - 전: 대한의원 본관 현관이 1909년 부속의학교 졸업식에서 50년 뒤 1959년 대한민국 제1회 인턴 수료식으로 이어진 의학교육의 무대였음을 보여 줍니다.
    - 후: 대한의원 본관 현관이 1959년 대한민국 제1회 인턴 수료 기념촬영의 무대였음을 보여 줍니다.
  - `cultural_content_application`
    - 전: 1909년 한구 18933(제2회 졸업) 대 1959년 cid=10664(제1회 인턴 수료) 50년 간격 본관 현관 기념사진 대비 콘텐츠 참고.
    - 후: 한구 18933(부속의학교 제2회 졸업) 대 1959년 cid=10664(제1회 인턴 수료) 본관·의학교 현관 기념사진 대비 콘텐츠 참고.
  - `map_alignment_notes`
    - 전: daehan_main 현관 계단과 포치 내측 유리문 구성을 1909년·1946년 사진과 시계열 비교합니다.
    - 후: daehan_main 현관 계단과 포치 내측 유리문 구성을 1946년·1958년 사진과 시계열 비교합니다.

### No. 234 (`en_usarch_rutgers_murakami`)
- **수정한 파일**: `contents/manifest_combined.json`, `contents/english/manifest.json`, `contents/english/english_catalog.csv`, `contents/콘텐츠_전체목록.csv`, `contents/콘텐츠_전체목록.md`, `contents/english/README.md`
- **뺀 글자·문장**:
  - `date_or_period의 'c. 1908-1915 대한의원·총독부의원 초기' (럿거스 SCUA 원문은 undated만 기재)`
  - `(참고: 기존 위키 출처 링크를 럿거스대 공식 아카이브 레코드 주소로 교체함; 촬영자 'K. Murakami'·해상도 '4537x3653 px'는 럿거스 아카이브 레코드에 미표기이므로 제외)`
- **고치기 전 → 고친 뒤**:
  - `date_or_period`
    - 전: undated (Rutgers SCUA MC 1015; c. 1908-1915 대한의원·총독부의원 초기)
    - 후: undated (Rutgers SCUA MC 1015)
  - `summary`
    - 전: 미국 럿거스대학교 특수자료실(New Brunswick Special Collections) 윌리엄 엘리엇 그리피스 컬렉션(William Elliot Griffis Collection, MC 1015, PHOTOGRAPHS / KOREAN PHOTOGRAPHS, Box KP 16.5.1)에 소장·목록화된 초기 서울 대한의원 고사진("The Seoul Hospital,, undated") 아카이브 레코드이다. (참고: 기존 위키 출처 링크를 럿거스대 공식 아카이브 레코드 주소로 교체함; 촬영자 'K. Murakami'·해상도 '4537x3653 px'는 럿거스 아카이브 레코드에 미표기이므로 제외)
    - 후: 미국 럿거스대학교 특수자료실(New Brunswick Special Collections) 윌리엄 엘리엇 그리피스 컬렉션(William Elliot Griffis Collection, MC 1015, PHOTOGRAPHS / KOREAN PHOTOGRAPHS, Box KP 16.5.1)에 소장·목록화된 초기 서울 대한의원 고사진("The Seoul Hospital,, undated") 아카이브 레코드이다.

### No. 238 (`en_wiki_kenkichi_yabashi`)
- **수정한 파일**: `contents/manifest_combined.json`, `contents/english/manifest.json`, `contents/english/english_catalog.csv`, `contents/콘텐츠_전체목록.csv`, `contents/english/README.md`
- **뺀 글자·문장**:
  - `media_format_or_resolution: 'English Wikipedia (CC BY-SA 4.0)'`
  - `korean_research_status / english_subcategory: 'english_wikipedia_partial'`
  - `author_origin: 'English Wikipedia community (global English reference)'`
  - `summary의 '대한의원 건축 감독에 관여한'(NDL 해당 페이지 미수록), 오역 '임시위원건축국'(원문 臨時議院建築局→임시의원건축국), '(기존 영문 위키백과 출처를 비위키 1차 기관 기록인 NDL 공식 페이지로 교체하고 위키 미확인 생몰일 문구를 삭제함)'`
- **고치기 전 → 고친 뒤**:
  - `english_subcategory`
    - 전: english_wikipedia_partial
    - 후: non_wiki_primary_institutional_replacement
  - `korean_research_status`
    - 전: english_wikipedia_partial
    - 후: non_wiki_primary_institutional_replacement
  - `author_origin`
    - 전: English Wikipedia community (global English reference)
    - 후: National Diet Library, Japan (일본 국립국회도서관 공식 기획전)
  - `media_format_or_resolution`
    - 전: English Wikipedia (CC BY-SA 4.0)
    - 후: 웹 기획전 해설 (일본 국립국회도서관 『本の万華鏡』 제28회 제2장)
  - `rights_and_usage`
    - 전: 일본 국립국회도서관 공식 공개 웹 기획전 기록 (출처 표기·비위키 대체 출처)
    - 후: 일본 국립국회도서관(NDL) 공식 공개 웹 기획전 (출처 표기)
  - `summary`
    - 전: 일본 국립국회도서관(NDL) 공식 디지털 기획전 『本の万華鏡』 제28회 제2장 기록으로, 대한의원 건축 감독에 관여한 대장성 건축관료 야바시 켄키치(矢橋賢吉)가 대장성 임시위원건축국(후의 영선관재국) 기사장으로 활동하다 1927년(쇼와 2년) 상량식 직후 급서한 사실을 전한다. (기존 영문 위키백과 출처를 비위키 1차 기관 기록인 NDL 공식 페이지로 교체하고 위키 미확인 생몰일 문구를 삭제함)
    - 후: 일본 국립국회도서관(NDL) 공식 디지털 기획전 『本の万華鏡』 제28회 제2장 기록으로, 대장성 임시의원건축국(후의 영선관재국) 기사장 야바시 켄키치(矢橋賢吉)가 건축을 지도하다 1927년(쇼와 2년) 상량식 직후 급서한 사실을 전한다.

### No. 239 (`en_wiki_snuh_massacre_1950`)
- **수정한 파일**: `contents/manifest_combined.json`, `contents/english/manifest.json`, `contents/english/english_catalog.csv`, `contents/콘텐츠_전체목록.csv`, `contents/english/README.md`
- **뺀 글자·문장**:
  - `media_format_or_resolution: 'English Wikipedia (CC BY-SA 4.0)'`
  - `korean_research_status / english_subcategory: 'english_wikipedia_partial'`
  - `author_origin: 'English Wikipedia community (global English reference)'`
  - `summary의 '(기존 영문 위키백과 출처를 비위키 1차 기관 문서인 진실화해위원회 공식 보고서로 교체함)'`
- **고치기 전 → 고친 뒤**:
  - `english_subcategory`
    - 전: english_wikipedia_partial
    - 후: non_wiki_primary_institutional_replacement
  - `korean_research_status`
    - 전: english_wikipedia_partial
    - 후: non_wiki_primary_institutional_replacement
  - `author_origin`
    - 전: English Wikipedia community (global English reference)
    - 후: 진실·화해를위한과거사정리위원회 (TRC Korea)
  - `media_format_or_resolution`
    - 전: English Wikipedia (CC BY-SA 4.0)
    - 후: 공식 진실규명 결정 보고서 PDF (진실·화해를위한과거사정리위원회, p.477)
  - `rights_and_usage`
    - 전: 대한민국 진실·화해를위한과거사정리위원회 공식 공개 결정 보고서 (비위키 대체 출처)
    - 후: 대한민국 진실·화해를위한과거사정리위원회 공식 공개 결정 보고서 (출처 표기)
  - `summary`
    - 전: 진실·화해를위한과거사정리위원회 공식 진실규명 결정 보고서(p.477) 기록으로, 한국전쟁 발발 직후인 1950년 6월 28일부터 6월 29일 사이 서울시 종로구 연건동 서울대병원에서 국군 전상병과 민간인 입원 환자들이 적대세력에 의해 집단 희생된 사건의 진실규명 결정 사안을 담고 있다. (기존 영문 위키백과 출처를 비위키 1차 기관 문서인 진실화해위원회 공식 보고서로 교체함)
    - 후: 진실·화해를위한과거사정리위원회 공식 진실규명 결정 보고서(p.477) 기록으로, 한국전쟁 발발 후인 1950년 6월 28일부터 6월 29일 사이 서울시 종로구 연건동에 소재해 있는 서울대병원에서 국군 전상병과 민간인 입원 환자들이 적대세력에 의해 집단 희생된 사실에 대해 진실규명 결정한 사례를 담고 있다.

### No. 240 (`en_wiki_chang_kyongju_yh`)
- **수정한 파일**: `contents/manifest_combined.json`, `contents/english/manifest.json`, `contents/english/english_catalog.csv`, `contents/콘텐츠_전체목록.csv`, `contents/콘텐츠_전체목록.md`, `contents/english/README.md`
- **뺀 글자·문장**:
  - `date_or_period의 '조선 영조 24년' (E0048260 원문 발췌 미수록)`
  - `media_format_or_resolution: 'English Wikipedia (CC BY-SA 4.0)'`
  - `korean_research_status / english_subcategory: 'english_wikipedia_partial'`
  - `author_origin: 'English Wikipedia community (global English reference)'`
  - `summary의 '조선 후기 도화서 화원'(발췌 미수록) 및 '(기존 영문 위키백과 출처를 비위키 1차 기관 백과사전으로 교체하고, 대체 기록에 미확인된 위키 문구 ... 표기를 삭제함)'`
- **고치기 전 → 고친 뒤**:
  - `date_or_period`
    - 전: 1748년 (조선 영조 24년 숙종 어진 모사 주관화사)
    - 후: 1748년 (숙종 어진 모사 주관화사)
  - `english_subcategory`
    - 전: english_wikipedia_partial
    - 후: non_wiki_primary_institutional_replacement
  - `korean_research_status`
    - 전: english_wikipedia_partial
    - 후: non_wiki_primary_institutional_replacement
  - `author_origin`
    - 전: English Wikipedia community (global English reference)
    - 후: 한국학중앙연구원 (한국민족문화대백과사전)
  - `media_format_or_resolution`
    - 전: English Wikipedia (CC BY-SA 4.0)
    - 후: 온라인 기관 백과사전 항목 (한국학중앙연구원 한국민족문화대백과사전 E0048260)
  - `rights_and_usage`
    - 전: 한국학중앙연구원 한국민족문화대백과사전 공개 서지 (비위키 대체 출처)
    - 후: 한국학중앙연구원 한국민족문화대백과사전 공개 서지 (출처 표기)
  - `summary`
    - 전: 한국학중앙연구원 한국민족문화대백과사전 「장경주」(E0048260) 항목으로, 조선 후기 도화서 화원 장경주(張敬周)가 1748년 숙종 어진 모사 때 주관화사로 뽑혀 장득만·진응회·김희성·함세휘·정홍래·박태환 등과 함께 작업한 사실을 전한다. (기존 영문 위키백과 출처를 비위키 1차 기관 백과사전으로 교체하고, 대체 기록에 미확인된 위키 문구 'b. 1710'·'Yeonghuijeon Hall / Seonwonjeon Hall' 표기를 삭제함)
    - 후: 한국학중앙연구원 한국민족문화대백과사전 「장경주」(E0048260) 항목으로, 장경주(張敬周)가 1748년 숙종 어진 모사 때 다시 주관화사로 뽑혀 장득만·진응회·김희성·함세휘·정홍래·박태환 등과 함께 작업한 사실을 전한다.

## 검증 명령 실행 결과 (2026-12-17)

- **위키 문자열 전수 검색** (`contents/` 전체 CSV·JSON·MD·TXT 대상, `verify_results/` 제외, 정규식 `(wikipedia|위키백과|나무위키)` 대소문자 무시):
  - `Total wikipedia/위키백과/나무위키 hits across all CSV/manifests/cards/MD: 0`
- **174번 `1909` 잔존 검사** (`contents/media/kr_media_hangeul_18933_1908_album.md`):
  - 9행 표준 시대 명칭(`1기 · 1908 (대한의원 창건, 1907–1909)`) 1건 외 `1909년 11월`·재임기간 추론 문구 0건
- **통합 목록 무결성**:
  - `CSV rows: 252`, `manifest_combined.json totalItems: 252`, `uniqueSourceUrls: 252/252`
