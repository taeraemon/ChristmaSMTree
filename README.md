# ChristmaSMTree

PCB로 만든 크리스마스 트리. LED가 붙은 날개 보드 여섯 장을 받침 보드에 꽂아서 세운다. 화분의 여섯 면에는 산타와 순록 같은 그림이 있고, 안쪽에서 LED를 켜면 그림자로 비친다.

<p align="center">
  <img src="01_Documents/src/figures/photo.jpg" width="60%" alt="불을 켠 실물 사진">
  <img src="01_Documents/src/figures/exploded.jpg" width="31%" alt="부품을 펼친 그림">
</p>

LED 432개는 ESP32-C3 하나로 켠다. 휴대폰을 Wi-Fi로 연결해 조명 효과 열두 가지와 캐럴을 고른다. 18650 셀 하나로 두 시간 남짓 켜지고 USB-C로 충전한다. 지름 114 mm, 높이 230 mm쯤이다.

보드는 JLCPCB에서 부품까지 붙여서 받고 나머지는 3D 프린터로 뽑는다. 납땜 없이 볼트 아홉 개로 조립한다.

<p align="center">
  <img src="01_Documents/src/figures/panels.jpg" width="95%" alt="날개 보드 6장이 든 판과 받침 보드">
</p>

맨 위 사진은 [v1.0](https://github.com/taeraemon/ChristmaSMTree/releases/tag/v1.0)으로 만든 첫 세트이고 나머지 그림은 지금 파일을 렌더링한 것이다.

## 문서

- [설계 문서](01_Documents/01_ChristmaSMTree.pdf): 구조, 회로, 사용법
- [제작 자료](01_Documents/02_ChristmaSMTree_Production.pdf): 비용, JLCPCB 주문, 부품, 3D 출력, 회로도
- [조립 설명서](01_Documents/03_ChristmaSMTree_Assembly.pdf)

## 폴더

- [`01_Documents`](01_Documents): 문서 PDF. `src`에 tex, 그림, 브라우저로 여는 3D 미리보기
- [`02_Hardware/Electrical`](02_Hardware/Electrical): 날개(`Tree`)와 받침(`Base`)의 KiCad 10 프로젝트, 주문 파일
- [`02_Hardware/Mechanical`](02_Hardware/Mechanical): 3D 출력물의 STL
- [`03_Software/firmware`](03_Software/firmware): ESP32-C3 펌웨어 (PlatformIO)
- [`06_References/sound`](06_References/sound): 캐럴 녹음

보드, 출력물, 그림을 만드는 Python 코드는 각 폴더의 `scripts`(문서는 `01_Documents/src/scripts`, 소프트웨어는 `03_Software/tools`)에 있다.
