#!/usr/bin/env python3
import http.server, urllib.request, urllib.parse, json, os, sys

PORT     = int(os.environ.get('PORT', 8080))
FRED_KEY = os.environ.get('FRED_API_KEY', '').strip()
DIR      = os.path.dirname(os.path.abspath(__file__))

class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=DIR, **kw)

    def send_json(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path_only = urllib.parse.urlparse(self.path).path

        # ── 진단용 ──
        if path_only == '/health':
            self.send_json(200, {
                'status'   : 'ok',
                'server'   : 'server.py running',
                'fred_key' : 'SET (' + str(len(FRED_KEY)) + ' chars)' if FRED_KEY else 'MISSING',
                'port'     : PORT,
                'files'    : sorted(os.listdir(DIR))[:20],
            })
            return

        # ── 루트 ──
        if path_only in ('/', ''):
            self.path = '/macro_dashboard.html'
            return super().do_GET()

        # ── FRED 프록시 ──
        if path_only == '/fred':
            qs    = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            sid   = qs.get('series_id', [''])[0]
            start = qs.get('observation_start', ['2020-01-01'])[0]

            if not FRED_KEY:
                self.send_json(500, {'error_message':
                    'FRED_API_KEY 환경변수가 없습니다. Railway Variables 탭에서 추가하세요.'})
                return
            if not sid:
                self.send_json(400, {'error_message': 'series_id 파라미터 없음'})
                return

            try:
                fred_url = (
                    'https://api.stlouisfed.org/fred/series/observations'
                    '?series_id='          + urllib.parse.quote(sid)
                    + '&api_key='          + urllib.parse.quote(FRED_KEY)
                    + '&file_type=json'
                    + '&observation_start='+ urllib.parse.quote(start)
                    + '&sort_order=asc'
                )
                req = urllib.request.Request(
                    fred_url, headers={'User-Agent': 'MacroDashboard/1.0'})
                with urllib.request.urlopen(req, timeout=20) as r:
                    data = r.read()

                self.send_response(200)
                self.send_header('Content-Type', 'application/json; charset=utf-8')
                self.send_header('Access-Control-Allow-Origin', '*')
                self.send_header('Cache-Control', 'no-store')
                self.send_header('Content-Length', str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                print('  OK  ' + sid, flush=True)

            except urllib.error.HTTPError as e:
                body = e.read().decode('utf-8', errors='replace')
                print('  FRED ERR ' + sid + ' ' + str(e.code) + ' ' + body[:150], flush=True)
                self.send_json(500, {'error_message':
                    'FRED ' + str(e.code) + ': ' + body[:200]})
            except Exception as e:
                print('  ERR ' + sid + ' ' + str(e), flush=True)
                self.send_json(500, {'error_message': str(e)})
            return

        # ── 정적 파일 ──
        super().do_GET()

    def log_message(self, fmt, *args):
        pass

if __name__ == '__main__':
    os.chdir(DIR)
    print('\n' + '=' * 54, flush=True)
    print('  Macro Dashboard Server', flush=True)
    print('=' * 54, flush=True)
    if FRED_KEY:
        masked = FRED_KEY[:4] + '****' + FRED_KEY[-4:] if len(FRED_KEY) > 8 else '****'
        print('  FRED KEY : ' + masked + '  (' + str(len(FRED_KEY)) + '자)', flush=True)
    else:
        print('  !! FRED_API_KEY 없음 !!', flush=True)
        print('     로컬  : set FRED_API_KEY=키   (윈도우)', flush=True)
        print('     Railway: Variables 탭에서 추가', flush=True)
    print('  PORT     : ' + str(PORT), flush=True)
    print('  진단     : /health', flush=True)
    print('=' * 54 + '\n', flush=True)

    with http.server.ThreadingHTTPServer(('0.0.0.0', PORT), Handler) as srv:
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            print('\n서버 종료')
