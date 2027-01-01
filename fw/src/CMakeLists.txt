# tree.local 이름 응답기는 ESP-IDF에 든 lwIP의 것을 쓴다. IDF가 컴파일하지 않는 파일이라 여기서 함께 컴파일한다
idf_build_get_property(idf IDF_PATH)
set(mdns ${idf}/components/lwip/lwip/src/apps/mdns)
idf_component_register(SRCS "main.cpp" ${mdns}/mdns.c ${mdns}/mdns_out.c ${mdns}/mdns_domain.c INCLUDE_DIRS ".")
target_compile_definitions(${COMPONENT_LIB} PRIVATE LWIP_MDNS_RESPONDER=1 LWIP_MDNS_SEARCH=0)
