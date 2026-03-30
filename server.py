#!/usr/bin/env python3
import http.server, urllib.request, urllib.parse, json, os, sys

PORT     = int(os.environ.get('PORT', 8080))
FRED_KEY = os.environ.get('FRED_API_KEY', '').strip()
DIR      = os.path.dirname(os.path.abspath(__file__))

class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=DIR, **kw)

    def send_json(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path in ('/', ''):
            self.path = '/macro_dashboard.html'
            return super().do_GET()

        if self.path.startswith('/fred?'):
            qs    = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            sid   = qs.get('series_id', [''])[0]
            start = qs.get('observation_start', ['2020-01-01'])[0]

            if not FRED_KEY:
                self.send_json(500, {'error_message': 'FRED_API_KEY 환경변수가 없습니다. Railway Variables 탭을 확인하세요.'})
                return
            if not sid:
                self.send_json(400, {'error_message': 'series_id 없음'})
                return

            try:
                fred_url = (
                    'https://api.stlouisfed.org/fred/series/observations'
                    '?series_id=' + urllib.parse.quote(sid)
                    + '&api_key=' + urllib.parse.quote(FRED_KEY)
                    + '&file_type=json'
                    + '&observation_start=' + urllib.parse.quote(start)
                    + '&sort_order=asc'
                )
                req = urllib.request.Request(fred_url,
                    headers={'User-Agent': 'MacroDashboard/1.0'})
                with urllib.request.urlopen(req, timeout=20) as r:
                    data = r.read()

                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Access-Control-Allow-Origin', '*')
                self.send_header('Content-Length', str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                print('  OK  ' + sid)

            except urllib.error.HTTPError as e:
                body = e.read().decode('utf-8', errors='replace')
                print('  FRED ERR ' + sid + ': ' + str(e.code) + ' ' + body[:120])
                self.send_json(500, {'error_message': 'FRED API 오류 ' + str(e.code) + ': ' + body[:200]})
            except Exception as e:
                print('  ERR ' + sid + ': ' + str(e))
                self.send_json(500, {'error_message': str(e)})
        else:
            super().do_GET()

    def log_message(self, fmt, *args):
        pass

if __name__ == '__main__':
    os.chdir(DIR)
    print('\n' + '='*52)
    print('  Macro Dashboard Server')
    print('='*52)
    if not FRED_KEY:
        print('\n  !! FRED_API_KEY 환경변수가 없습니다 !!')
        print('  로컬 실행:')
        print('    export FRED_API_KEY=여기에키입력')
        print('    python3 server.py')
        print('\n  Railway: Variables 탭에서 FRED_API_KEY 추가')
    else:
        masked = FRED_KEY[:4] + '****' + FRED_KEY[-4:] if len(FRED_KEY) > 8 else '****'
        print('\n  FRED KEY : ' + masked + ' (길이: ' + str(len(FRED_KEY)) + '자)')
        print('  PORT     : ' + str(PORT))
        print('  접속     : http://localhost:' + str(PORT))
    print('\n  종료: Ctrl+C')
    print('='*52 + '\n')
    sys.stdout.flush()

    with http.server.ThreadingHTTPServer(('0.0.0.0', PORT), Handler) as srv:
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            print('\n서버 종료')
