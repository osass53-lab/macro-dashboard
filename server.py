#!/usr/bin/env python3
"""
Macro Dashboard Server
- 로컬:   python3 server.py  →  http://localhost:8080
- Railway: FRED_API_KEY 환경변수 설정 후 배포
"""
import http.server, urllib.request, urllib.parse, json, os

PORT     = int(os.environ.get('PORT', 8080))
FRED_KEY = os.environ.get('FRED_API_KEY', '')   # Railway 환경변수에서 읽음
DIR      = os.path.dirname(os.path.abspath(__file__))

class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=DIR, **kw)

    def do_GET(self):
        # 루트 접속 시 대시보드로
        if self.path in ('/', ''):
            self.path = '/macro_dashboard.html'
            return super().do_GET()

        # FRED 프록시
        if self.path.startswith('/fred?'):
            try:
                qs    = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
                sid   = qs.get('series_id', [''])[0]
                start = qs.get('observation_start', ['2020-01-01'])[0]

                if not FRED_KEY:
                    raise Exception('FRED_API_KEY 환경변수가 설정되지 않았습니다.')
                if not sid:
                    raise Exception('series_id 파라미터가 없습니다.')

                fred_url = (
                    "https://api.stlouisfed.org/fred/series/observations"
                    "?series_id=" + sid
                    + "&api_key=" + FRED_KEY
                    + "&file_type=json&observation_start=" + start + "&sort_order=asc"
                )
                req = urllib.request.Request(fred_url,
                    headers={'User-Agent': 'MacroDashboard/1.0'})
                with urllib.request.urlopen(req, timeout=15) as r:
                    data = r.read()

                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Access-Control-Allow-Origin', '*')
                self.end_headers()
                self.wfile.write(data)
                print("  OK  " + sid)

            except Exception as e:
                err = json.dumps({'error_message': str(e)}).encode()
                self.send_response(500)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Access-Control-Allow-Origin', '*')
                self.end_headers()
                self.wfile.write(err)
                print("  ERR " + str(e))
        else:
            super().do_GET()

    def log_message(self, fmt, *args):
        pass

if __name__ == '__main__':
    os.chdir(DIR)
    print("\n" + "="*52)
    print("  Macro Dashboard Server")
    print("="*52)
    if not FRED_KEY:
        print("\n  !! FRED_API_KEY 환경변수가 없습니다 !!")
        print("  로컬 실행 시:")
        print("  export FRED_API_KEY=your_key_here")
        print("  python3 server.py")
    else:
        masked = FRED_KEY[:4] + '****' + FRED_KEY[-4:]
        print("\n  FRED API KEY : " + masked)
        print("  접속         : http://localhost:" + str(PORT))
    print("\n  종료: Ctrl+C")
    print("="*52 + "\n")

    with http.server.ThreadingHTTPServer(('0.0.0.0', PORT), Handler) as srv:
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            print("\n서버 종료")
