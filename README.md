# ChristmaSMTree

PCB로 만든 크리스마스 트리. LED가 붙은 날개 보드 여섯 장을 받침 보드에 꽂아서 세운다. 화분의 여섯 면에는 산타와 순록 같은 그림이 있고, 안쪽에서 LED를 켜면 그림자로 비친다.

<p align="center">
  <img src="docs/photo.jpg" width="60%" alt="불을 켠 실물 사진">
  <img src="sim/exploded.jpg" width="31%" alt="부품을 펼친 그림">
</p>

LED는 432개이고 ESP32-C3가 조명 효과 열두 가지를 만든다. 휴대폰을 Wi-Fi로 연결해서 효과를 고르고, 버저로 캐럴도 나온다. 18650 셀 하나로 두 시간 남짓 켜지고 USB-C로 충전한다. 지름은 114 mm, 높이는 230 mm쯤 된다.

보드는 JLCPCB에서 부품까지 붙여서 받고 나머지는 3D 프린터로 뽑는다. 납땜 없이 볼트 아홉 개로 조립한다.

<p align="center">
  <img src="sim/panels.jpg" width="95%" alt="날개 보드 6장이 든 판과 받침 보드">
</p>

맨 위 사진은 [v1.0](https://github.com/taeraemon/ChristmaSMTree/releases/tag/v1.0)으로 만든 첫 세트이고, 나머지 그림은 지금 파일을 렌더링한 것이다.

## 파일

- [설계 문서](docs/ChristmaSMTree.pdf): 회로, 비용, JLCPCB 주문, 3D 출력, 사용법
- [조립 설명서](docs/ChristmaSMTree_Assembly.pdf)
- [`hw/Tree`](hw/Tree), [`hw/Base`](hw/Base): 날개 보드와 받침 보드의 KiCad 10 프로젝트, 주문 파일
- [`hw/Print`](hw/Print): 3D 출력물
- [`fw`](fw): ESP32-C3 펌웨어 (PlatformIO)
- [`sim`](sim): 렌더링한 그림, 브라우저로 여는 3D 미리보기
- [`tools`](tools): 보드, 출력물, 그림을 만드는 스크립트
