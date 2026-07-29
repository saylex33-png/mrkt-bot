import requests
import json
import time
import hashlib
import base64
import qrcode
from urllib.parse import urlparse, parse_qs, urlencode
from typing import Optional, Dict
from flask import Flask, request, redirect, session, jsonify, send_file
from io import BytesIO

app = Flask(__name__)
app.secret_key = 'your_secret_key_here'

class TelegramAuthViaPhone:
    """
    Авторизация через подтверждение с телефона
    Ссылка/QR-код открывается на телефоне -> подтверждение -> токен на ПК
    """
    
    def __init__(self):
        self.base_url = "https://www.mrkt.land"
        self.api_url = "https://api.mrkt.land"
        self.oauth_url = "https://oauth.telegram.org"
        self.session = requests.Session()
        
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/148.0.0.0 YaBrowser/26.6.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8',
            'Accept-Language': 'ru,en;q=0.9',
        })
        
        self.auth_params = {}
        self.access_token = None
        self.code = None
        self.qtoken = None
        self.stel_token = None
        self.session_id = None
        self.pending_auths = {}  # Хранилище для ожидающих авторизаций
    
    def generate_auth_link(self) -> Dict:
        """
        Генерация ссылки для авторизации с телефона
        Возвращает: URL и QR-код для сканирования
        """
        print("\n" + "="*60)
        print("🔐 ГЕНЕРАЦИЯ ССЫЛКИ ДЛЯ АВТОРИЗАЦИИ")
        print("="*60)
        
        # Шаг 1: Получаем OAuth параметры
        url = f"{self.api_url}/api/v1/tg_openid/login"
        params = {
            'redirectUri': f'{self.base_url}/ru',
            'languageCode': 'en',
        }
        
        resp = self.session.get(url, params=params, allow_redirects=True)
        print(f"📥 Статус: {resp.status_code}")
        
        parsed = urlparse(resp.url)
        q = parse_qs(parsed.query)
        self.auth_params = {k: v[0] for k, v in q.items()}
        
        print(f"✅ State: {self.auth_params.get('state')}")
        
        # Шаг 2: Генерируем ссылку для телефона
        # Это ссылка на страницу авторизации Telegram
        auth_url = (
            f"{self.oauth_url}/auth"
            f"?client_id={self.auth_params['client_id']}"
            f"&redirect_uri={self.base_url}/api/v1/tg_openid/callback"
            f"&response_type=code"
            f"&scope=openid%20profile"
            f"&state={self.auth_params['state']}"
            f"&code_challenge={self.auth_params['code_challenge']}"
            f"&code_challenge_method=S256"
        )
        
        # Генерируем QR-код
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )
        qr.add_data(auth_url)
        qr.make(fit=True)
        
        img = qr.make_image(fill_color="black", back_color="white")
        
        # Сохраняем в память
        img_io = BytesIO()
        img.save(img_io, 'PNG')
        img_io.seek(0)
        
        return {
            'url': auth_url,
            'qr_code': img_io,
            'state': self.auth_params['state']
        }
    
    def wait_for_confirmation(self, timeout: int = 120) -> bool:
        """
        Ожидание подтверждения с телефона
        """
        print("\n" + "="*60)
        print("⏳ ОЖИДАНИЕ ПОДТВЕРЖДЕНИЯ")
        print("="*60)
        print("📱 Отсканируйте QR-код или перейдите по ссылке на телефоне")
        print("👆 Подтвердите вход в Telegram")
        print(f"⏱️ Таймаут: {timeout} секунд")
        
        if not self.auth_params:
            print("❌ Нет auth_params")
            return False
        
        params = {
            'client_id': self.auth_params['client_id'],
            'origin': self.base_url,
            'return_to': f'{self.api_url}/api/v1/tg_openid/callback',
            'state': self.auth_params['state'],
            'scope': self.auth_params['scope'],
            'redirect_uri': self.auth_params['redirect_uri'],
            'code_challenge': self.auth_params['code_challenge'],
            'code_challenge_method': self.auth_params['code_challenge_method'],
            'response_type': 'code'
        }
        
        start = time.time()
        dots = 0
        
        while time.time() - start < timeout:
            time.sleep(2)
            dots += 1
            if dots % 5 == 0:
                print(f"⏳ Ожидание... {int(time.time() - start)}с")
            
            resp = self.session.post(
                f"{self.oauth_url}/auth/login",
                params=params,
                headers={'Content-Type': 'application/x-www-form-urlencoded'}
            )
            
            try:
                data = resp.json()
                status = data.get('status')
                
                if status == 'confirmed':
                    print("\n✅ ПОДТВЕРЖДЕНО!")
                    self.stel_token = self.session.cookies.get('stel_token')
                    return True
                elif status == 'consumed':
                    print("\n📥 Код получен, вход выполняется...")
                    continue
            except:
                continue
        
        print("\n⏰ Таймаут истек")
        return False
    
    def get_access_token(self) -> Optional[str]:
        """
        Получение access_token после подтверждения
        """
        print("\n" + "="*60)
        print("🔑 ПОЛУЧЕНИЕ ACCESS_TOKEN")
        print("="*60)
        
        # Делаем запрос к callback
        callback_url = f"{self.api_url}/api/v1/tg_openid/callback"
        params = {'state': self.auth_params['state']}
        
        resp = self.session.get(callback_url, params=params, allow_redirects=False)
        print(f"📥 Статус: {resp.status_code}")
        
        # Проверяем куки
        cookies = self.session.cookies.get_dict()
        print(f"🍪 Куки: {cookies}")
        
        access_token = cookies.get('access_token')
        if access_token:
            print(f"✅ Получен access_token: {access_token}")
            self.access_token = access_token
            return access_token
        
        # Если есть code в Location
        location = resp.headers.get('Location', '')
        if 'code=' in location:
            parsed = urlparse(location)
            q = parse_qs(parsed.query)
            code = q.get('code', [None])[0]
            if code:
                print(f"✅ Получен code: {code[:20]}...")
                
                # Обмениваем code на токен
                resp = self.session.get(
                    callback_url,
                    params={'code': code, 'state': self.auth_params['state']},
                    allow_redirects=False
                )
                
                cookies = self.session.cookies.get_dict()
                access_token = cookies.get('access_token')
                if access_token:
                    print(f"✅ Получен access_token: {access_token}")
                    self.access_token = access_token
                    return access_token
        
        return None
    
    def full_auth(self) -> Optional[str]:
        """
        Полный процесс авторизации с телефона
        """
        # Генерируем ссылку
        auth_data = self.generate_auth_link()
        
        print("\n" + "="*60)
        print("📱 АВТОРИЗАЦИЯ ЧЕРЕЗ ТЕЛЕФОН")
        print("="*60)
        print(f"\n🔗 Ссылка для авторизации:")
        print(f"{auth_data['url']}")
        print("\n📱 ИЛИ отсканируйте QR-код:")
        print(f"   (QR-код сохранен в файл 'qr_code.png')")
        
        # Сохраняем QR-код
        with open('qr_code.png', 'wb') as f:
            f.write(auth_data['qr_code'].getvalue())
        print("   ✅ QR-код сохранен в 'qr_code.png'")
        
        # Ждем подтверждения
        if not self.wait_for_confirmation():
            return None
        
        # Получаем токен
        return self.get_access_token()


# ============================================
# FLASK ПРИЛОЖЕНИЕ ДЛЯ ВЕБ-ВЕРСИИ
# ============================================

# Хранилище сессий
auth_sessions = {}

@app.route('/')
def index():
    """Главная страница"""
    return '''
    <!DOCTYPE html>
    <html>
    <head>
        <title>MRKT Login</title>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <style>
            body { 
                font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Arial, sans-serif;
                display: flex; 
                justify-content: center; 
                align-items: center; 
                min-height: 100vh; 
                margin: 0; 
                background: #0a0a0a;
                color: #fff;
            }
            .container { 
                text-align: center; 
                background: #1a1a1a; 
                padding: 40px; 
                border-radius: 16px; 
                max-width: 500px;
                box-shadow: 0 8px 32px rgba(0,0,0,0.5);
            }
            .qr-container {
                background: #fff;
                padding: 20px;
                border-radius: 12px;
                display: inline-block;
                margin: 20px 0;
            }
            .btn {
                display: inline-block;
                padding: 12px 24px;
                background: #0088cc;
                color: white;
                border-radius: 8px;
                text-decoration: none;
                font-weight: 600;
                transition: background 0.3s;
                border: none;
                cursor: pointer;
                font-size: 16px;
            }
            .btn:hover { background: #006699; }
            .btn-secondary {
                background: #2a2a2a;
                color: #fff;
            }
            .btn-secondary:hover { background: #3a3a3a; }
            .status {
                margin-top: 20px;
                padding: 12px;
                border-radius: 8px;
                background: #2a2a2a;
            }
            .status.success { background: #1a3a1a; color: #4caf50; }
            .status.error { background: #3a1a1a; color: #ff4444; }
            h1 { color: #fed813; }
            .code-box {
                background: #0a0a0a;
                padding: 12px;
                border-radius: 8px;
                word-break: break-all;
                font-size: 12px;
                font-family: monospace;
                margin: 10px 0;
            }
        </style>
    </head>
    <body>
        <div class="container">
            <h1>🔐 MRKT</h1>
            <p>Войдите через Telegram с телефона</p>
            
            <div id="auth-container">
                <button class="btn" onclick="startAuth()">Начать авторизацию</button>
                <div id="qr-container" style="display:none; margin-top:20px;">
                    <div class="qr-container">
                        <img id="qr-image" src="" alt="QR Code" style="width:200px;height:200px;">
                    </div>
                    <p>Отсканируйте QR-код камерой телефона<br>или перейдите по ссылке:</p>
                    <div class="code-box" id="auth-link"></div>
                    <button class="btn btn-secondary" onclick="copyLink()">Копировать ссылку</button>
                    <div id="status" class="status" style="display:none;">⏳ Ожидание подтверждения...</div>
                </div>
            </div>
            
            <div id="result" style="display:none; margin-top:20px;">
                <div class="status success">✅ Авторизация успешна!</div>
                <div class="code-box" id="token-display"></div>
            </div>
        </div>
        
        <script>
            let sessionId = null;
            
            function startAuth() {
                document.getElementById('auth-container').innerHTML = '<p>⏳ Генерация QR-кода...</p>';
                
                fetch('/auth/start', { method: 'POST' })
                    .then(res => res.json())
                    .then(data => {
                        if (data.success) {
                            sessionId = data.session_id;
                            document.getElementById('qr-image').src = '/auth/qr/' + sessionId;
                            document.getElementById('auth-link').textContent = data.url;
                            document.getElementById('qr-container').style.display = 'block';
                            document.getElementById('auth-container').innerHTML = '';
                            document.getElementById('status').style.display = 'block';
                            
                            checkStatus(sessionId);
                        }
                    });
            }
            
            function checkStatus(sessionId) {
                fetch('/auth/status/' + sessionId)
                    .then(res => res.json())
                    .then(data => {
                        if (data.status === 'confirmed') {
                            document.getElementById('status').style.display = 'none';
                            document.getElementById('result').style.display = 'block';
                            document.getElementById('token-display').textContent = data.token;
                        } else if (data.status === 'waiting') {
                            setTimeout(() => checkStatus(sessionId), 3000);
                        }
                    });
            }
            
            function copyLink() {
                const link = document.getElementById('auth-link').textContent;
                navigator.clipboard.writeText(link);
                alert('Ссылка скопирована!');
            }
        </script>
    </body>
    </html>
    '''

@app.route('/auth/start', methods=['POST'])
def auth_start():
    """Начало авторизации - генерация QR-кода"""
    auth = TelegramAuthViaPhone()
    auth_data = auth.generate_auth_link()
    
    session_id = hashlib.md5(str(time.time()).encode()).hexdigest()[:16]
    auth_sessions[session_id] = {
        'auth': auth,
        'status': 'waiting',
        'token': None,
        'created_at': time.time()
    }
    
    # Сохраняем QR-код
    qr_data = base64.b64encode(auth_data['qr_code'].getvalue()).decode('utf-8')
    
    return jsonify({
        'success': True,
        'session_id': session_id,
        'url': auth_data['url'],
        'qr': qr_data
    })

@app.route('/auth/qr/<session_id>')
def auth_qr(session_id):
    """Отдача QR-кода"""
    if session_id not in auth_sessions:
        return "Session not found", 404
    
    auth = auth_sessions[session_id]['auth']
    auth_data = auth.generate_auth_link()
    
    return send_file(auth_data['qr_code'], mimetype='image/png')

@app.route('/auth/status/<session_id>')
def auth_status(session_id):
    """Проверка статуса авторизации"""
    if session_id not in auth_sessions:
        return jsonify({'status': 'error', 'message': 'Session not found'})
    
    session_data = auth_sessions[session_id]
    auth = session_data['auth']
    
    # Проверяем статус
    if session_data['status'] == 'confirmed':
        return jsonify({
            'status': 'confirmed',
            'token': session_data['token']
        })
    
    # Пробуем получить токен
    token = auth.get_access_token()
    if token:
        session_data['status'] = 'confirmed'
        session_data['token'] = token
        return jsonify({
            'status': 'confirmed',
            'token': token
        })
    
    return jsonify({'status': 'waiting'})

@app.route('/auth/confirm/<session_id>')
def auth_confirm(session_id):
    """Callback для подтверждения (для Telegram)"""
    if session_id not in auth_sessions:
        return "Session not found", 404
    
    session_data = auth_sessions[session_id]
    auth = session_data['auth']
    
    # Получаем code из запроса
    code = request.args.get('code')
    state = request.args.get('state')
    
    if code and state:
        auth.code = code
        auth.auth_params['state'] = state
        token = auth.exchange_code_for_token()
        if token:
            session_data['status'] = 'confirmed'
            session_data['token'] = token
            return "✅ Авторизация подтверждена! Можете закрыть это окно."
    
    return "❌ Ошибка подтверждения", 400


# ============================================
# КОНСОЛЬНАЯ ВЕРСИЯ
# ============================================

def console_auth():
    """Консольная версия авторизации через телефон"""
    print("="*60)
    print("🔐 АВТОРИЗАЦИЯ ЧЕРЕЗ ТЕЛЕФОН")
    print("="*60)
    print("\n📱 Сейчас будет сгенерирован QR-код")
    print("   Отсканируйте его камерой телефона")
    print("   Или откройте ссылку на телефоне")
    print("   Подтвердите вход в Telegram")
    print("   На ПК будет получен access_token\n")
    
    auth = TelegramAuthViaPhone()
    token = auth.full_auth()
    
    if token:
        print("\n" + "="*60)
        print("✅ АВТОРИЗАЦИЯ УСПЕШНА!")
        print("="*60)
        print(f"🔑 ACCESS_TOKEN:\n{token}")
        print("="*60)
        
        # Проверяем токен
        print("\n🔍 Проверка токена...")
        headers = {
            'Authorization': f'Bearer {token}',
            'Content-Type': 'application/json'
        }
        try:
            resp = requests.get(
                'https://api.mrkt.land/api/v1/tasks',
                headers=headers,
                cookies=auth.session.cookies.get_dict()
            )
            print(f"📥 Статус: {resp.status_code}")
            if resp.status_code == 200:
                print("✅ Токен работает!")
        except Exception as e:
            print(f"❌ Ошибка: {e}")
    else:
        print("\n❌ АВТОРИЗАЦИЯ НЕ УДАЛАСЬ")


if __name__ == "__main__":
    # Выбор режима
    print("Выберите режим:")
    print("1. Консольная версия (с QR-кодом)")
    print("2. Web-версия (Flask сервер)")
    
    choice = input("Ваш выбор (1/2): ").strip()
    
    if choice == "2":
        print("\n🚀 Запуск Flask сервера на http://localhost:5000")
        app.run(host='0.0.0.0', port=5000, debug=True)
    else:
        console_auth()
