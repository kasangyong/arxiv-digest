/* 아무것도 가로채지 않는 서비스 워커.
 *
 * 같은 주소(kasangyong.github.io)의 블로그(Chirpy 테마)가 "/" 범위에 서비스 워커를 등록하고,
 * 한 번 받은 파일을 캐시에서 계속 꺼내 준다. 그래서 블로그를 방문한 브라우저에서는 이 사이트의
 * 옛날 페이지와 데이터가 며칠씩 남았다. 더 좁은 범위(/arxiv-digest/)에 이 워커를 등록하면
 * 이 경로의 요청은 이 워커가 맡게 되고, fetch 처리기가 없으므로 모든 요청이 그냥 네트워크로 간다.
 */
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (event) => event.waitUntil(self.clients.claim()));
