# ChristmaSMTree

직접 설계한 PCB 크리스마스 트리. 부품이 붙은 초록 보드 6장을 꽂아 세우면 눈 쌓인 전나무가 되고, 화분의 여섯 면은 안에서 LED가 비추는 그림자 랜턴이 된다.

<p align="center">
  <img src="docs/photo.jpg" width="60%" alt="불을 켠 실물 사진">
  <img src="sim/exploded.jpg" width="31%" alt="부품을 펼친 그림">
</p>

| | |
|---|---|
| **크기** | 지름 약 114 mm, 높이 약 230 mm |
| **LED** | 432개 (꼬마전구 336, 오너먼트 84, 랜턴 12) |
| **조종** | ESP32-C3. 휴대폰을 Wi-Fi로 연결하면 조종 페이지가 열린다 |
| **조명과 소리** | 조명 효과 12가지, 버저로 연주하는 오르골 8곡 |
| **전원** | 18650 셀 1개, USB-C 충전 |
| **조립** | 손납땜 없음. 보드를 꽂고 3D 출력물을 볼트로 조인다. [조립 설명서](docs/ChristmaSMTree_Assembly.pdf)가 한 동작씩 보여 준다 |

<p align="center">
  <img src="sim/panels.jpg" width="95%" alt="날개 보드 6장이 든 판과 받침 보드">
</p>

맨 위 사진은 출력물을 고치기 전([v1.0](https://github.com/taeraemon/ChristmaSMTree/releases/tag/v1.0))의 실물이고, 나머지 그림은 지금 제작 파일에서 뽑은 렌더링이다.

## 파일

| 폴더 | 내용 |
|---|---|
| [`docs`](docs/ChristmaSMTree.pdf) | 설계와 제작 안내 (PDF) |
| [`docs`](docs/ChristmaSMTree_Assembly.pdf) | 조립 설명서 (PDF) |
| [`hw/Tree`](hw/Tree), [`hw/Base`](hw/Base) | 날개 보드와 받침 보드. KiCad 10 프로젝트와 주문 파일 |
| [`hw/Print`](hw/Print) | 3D 출력물 |
| [`fw`](fw) | ESP32-C3 펌웨어 (PlatformIO) |
| [`sim`](sim) | 렌더링과 움직이는 3D 미리보기 |
| [`tools`](tools) | 보드, 출력물, 그림을 만드는 스크립트 |
