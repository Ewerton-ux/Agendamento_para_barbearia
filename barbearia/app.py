import functools
import os
import re
import secrets
import sqlite3
from datetime import date, datetime, timedelta
from urllib.parse import urlparse

from flask import (
    Flask,
    abort,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

import database as db

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'barbearia_super_secret_key_2026_dev')
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'

# Garantir que o banco de dados está pronto
db.init_db()

VALID_ROLES = ('cliente', 'dono', 'tecnico')
VALID_APPT_STATUSES = ('agendado', 'concluido', 'cancelado')
ROLE_LABELS = {
    'cliente': 'Cliente',
    'dono': 'Dono da Barbearia',
    'tecnico': 'Técnico',
}


# ==========================================
# JINJA FILTERS & CSRF / SECURITY HELPERS
# ==========================================
@app.template_filter('date_br')
def format_date_br(value):
    """Converte 'YYYY-MM-DD' para 'DD/MM/YYYY'."""
    if not value:
        return ''
    try:
        return datetime.strptime(str(value)[:10], '%Y-%m-%d').strftime('%d/%m/%Y')
    except ValueError:
        return str(value)


@app.template_filter('currency_br')
def format_currency_br(value):
    """Formata número para moeda brasileira (R$ 45,00)."""
    try:
        num = float(value or 0)
        return f"R$ {num:,.2f}".replace(',', 'X').replace('.', ',').replace('X', '.')
    except (ValueError, TypeError):
        return 'R$ 0,00'


@app.template_filter('digits_only')
def digits_only(value):
    """Extrai apenas dígitos de um telefone para links do WhatsApp."""
    return re.sub(r'\D', '', str(value or ''))


def get_csrf_token():
    if 'csrf_token' not in session:
        session['csrf_token'] = secrets.token_hex(32)
    return session['csrf_token']


@app.before_request
def csrf_protect():
    if request.method == 'POST':
        token = session.get('csrf_token')
        form_token = request.form.get('csrf_token') or request.headers.get('X-CSRF-Token')
        if not token or not form_token or not secrets.compare_digest(token, form_token):
            abort(403)


def _is_safe_redirect(target):
    if not target:
        return False
    parsed = urlparse(target)
    return not parsed.scheme and not parsed.netloc and target.startswith('/') and not target.startswith('//')


def _redirect_by_role(role):
    if role == 'tecnico':
        return redirect(url_for('tecnico_dashboard'))
    if role == 'dono':
        return redirect(url_for('dono_dashboard'))
    return redirect(url_for('agendar'))


def _parse_price(raw_value, default=0.0):
    if raw_value is None:
        return default
    cleaned = str(raw_value).strip().replace('R$', '').replace(' ', '').replace(',', '.')
    val = float(cleaned)
    if val < 0:
        raise ValueError('Preço negativo')
    return round(val, 2)


def _parse_int(raw_value, default=0, min_val=None, max_val=None):
    val = int(str(raw_value).strip())
    if min_val is not None and val < min_val:
        raise ValueError('Valor abaixo do mínimo')
    if max_val is not None and val > max_val:
        raise ValueError('Valor acima do máximo')
    return val


def _is_valid_date(date_str):
    try:
        datetime.strptime(str(date_str), '%Y-%m-%d')
        return True
    except (ValueError, TypeError):
        return False


def _is_valid_time(time_str):
    try:
        datetime.strptime(str(time_str), '%H:%M')
        return True
    except (ValueError, TypeError):
        return False


# ==========================================
# CONTEXT PROCESSOR & DECORATORS
# ==========================================
@app.context_processor
def inject_global_data():
    settings = db.get_all_settings()
    current_user = None
    if 'user_id' in session:
        with db.get_db() as conn:
            current_user = conn.execute(
                'SELECT id, name, email, phone, role FROM users WHERE id = ?',
                (session['user_id'],)
            ).fetchone()
    return {
        'settings': settings,
        'current_user': current_user,
        'today_str': date.today().strftime('%Y-%m-%d'),
        'tomorrow_str': (date.today() + timedelta(days=1)).strftime('%Y-%m-%d'),
        'csrf_token': get_csrf_token,
    }


def login_required(f):
    @functools.wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Por favor, faça login para acessar esta página.', 'warning')
            return redirect(url_for('login', next=request.path))
        return f(*args, **kwargs)
    return decorated_function


def role_required(allowed_roles):
    def decorator(f):
        @functools.wraps(f)
        def decorated_function(*args, **kwargs):
            if 'user_id' not in session:
                flash('Por favor, faça login.', 'warning')
                return redirect(url_for('login', next=request.path))
            user_role = session.get('role')
            if user_role not in allowed_roles:
                flash('Acesso não autorizado para o seu tipo de usuário.', 'danger')
                return _redirect_by_role(user_role)
            return f(*args, **kwargs)
        return decorated_function
    return decorator


# ==========================================
# AUTHENTICATION & INITIAL IDENTIFICATION
# ==========================================
@app.route('/', methods=['GET', 'POST'])
@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'user_id' in session:
        return _redirect_by_role(session.get('role'))

    selected_role = request.args.get('role', 'cliente')
    if selected_role not in VALID_ROLES:
        selected_role = 'cliente'
    next_url = request.args.get('next', '')

    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '').strip()
        role_type = request.form.get('role_type', 'cliente')
        next_form = request.form.get('next', '')

        with db.get_db() as conn:
            user = conn.execute('SELECT * FROM users WHERE LOWER(email) = ?', (email,)).fetchone()

        if user and check_password_hash(user['password_hash'], password):
            if role_type and user['role'] != role_type:
                perfil_correto = ROLE_LABELS.get(user['role'], user['role'])
                flash(
                    f'Seu e-mail está cadastrado como "{perfil_correto}". Selecione a opção "{perfil_correto}" para acessar.',
                    'warning'
                )
                return render_template('login.html', selected_role=user['role'], next_url=next_form)

            session['user_id'] = user['id']
            session['user_name'] = user['name']
            session['role'] = user['role']
            session['email'] = user['email']

            flash(f'Identificação confirmada! Bem-vindo(a), {user["name"]}.', 'success')

            if _is_safe_redirect(next_form):
                return redirect(next_form)
            return _redirect_by_role(user['role'])

        flash('E-mail ou senha inválidos. Por favor, confira seus dados de acesso.', 'danger')
        return render_template('login.html', selected_role=role_type, next_url=next_form)

    return render_template('login.html', selected_role=selected_role, next_url=next_url)


@app.route('/register', methods=['GET', 'POST'])
def register():
    if 'user_id' in session:
        return _redirect_by_role(session.get('role'))

    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip().lower()
        phone = request.form.get('phone', '').strip()
        password = request.form.get('password', '').strip()
        confirm_password = request.form.get('confirm_password', '').strip()

        if not name or not email or not password:
            flash('Por favor, preencha todos os campos obrigatórios.', 'warning')
            return render_template('register.html')

        if len(password) < 4:
            flash('A senha deve ter pelo menos 4 caracteres.', 'warning')
            return render_template('register.html')

        if password != confirm_password:
            flash('As senhas não coincidem.', 'danger')
            return render_template('register.html')

        with db.get_db() as conn:
            existing = conn.execute('SELECT id FROM users WHERE LOWER(email) = ?', (email,)).fetchone()
            if existing:
                flash('Este e-mail já está cadastrado. Faça login.', 'warning')
                return redirect(url_for('login'))

            pwd_hash = generate_password_hash(password)
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO users (name, email, phone, password_hash, role)
                VALUES (?, ?, ?, ?, 'cliente')
            ''', (name, email, phone, pwd_hash))
            conn.commit()
            new_id = cursor.lastrowid

        session['user_id'] = new_id
        session['user_name'] = name
        session['role'] = 'cliente'
        session['email'] = email

        flash('Conta de cliente criada com sucesso! Você já pode agendar seu horário.', 'success')
        return redirect(url_for('agendar'))

    return render_template('register.html')


@app.route('/logout')
def logout():
    session.clear()
    flash('Você saiu do sistema com segurança.', 'info')
    return redirect(url_for('login'))


# ==========================================
# CLIENTE ROUTES
# ==========================================
@app.route('/agendar', methods=['GET', 'POST'])
@login_required
def agendar():
    with db.get_db() as conn:
        services = conn.execute('SELECT * FROM services WHERE is_active = 1 ORDER BY price ASC').fetchall()

        if request.method == 'POST':
            service_id = request.form.get('service_id')
            appointment_date = request.form.get('appointment_date', '').strip()
            time_slot = request.form.get('time_slot', '').strip()
            notes = request.form.get('notes', '').strip()
            client_id = session['user_id']

            if not service_id or not appointment_date or not time_slot:
                flash('Selecione o serviço, data e horário desejados.', 'warning')
                return redirect(url_for('agendar'))

            if not _is_valid_date(appointment_date) or time_slot not in db.get_day_slots():
                flash('Data ou horário inválido.', 'danger')
                return redirect(url_for('agendar'))

            now = datetime.now()
            today_date = now.strftime('%Y-%m-%d')
            if appointment_date < today_date:
                flash('Não é possível agendar para uma data que já passou.', 'danger')
                return redirect(url_for('agendar'))

            if appointment_date == today_date and time_slot <= now.strftime('%H:%M'):
                flash('Este horário de hoje já passou. Escolha um horário futuro.', 'danger')
                return redirect(url_for('agendar'))

            service = conn.execute(
                'SELECT id FROM services WHERE id = ? AND is_active = 1',
                (service_id,)
            ).fetchone()
            if not service:
                flash('Serviço selecionado não está disponível.', 'danger')
                return redirect(url_for('agendar'))

            override = conn.execute(
                'SELECT is_available FROM barber_availability WHERE date_str = ? AND time_slot = ?',
                (appointment_date, time_slot)
            ).fetchone()

            if override and override['is_available'] == 0:
                flash('O barbeiro não estará disponível neste horário. Por favor escolha outro.', 'danger')
                return redirect(url_for('agendar'))

            existing = conn.execute(
                '''SELECT id FROM appointments
                   WHERE appointment_date = ? AND time_slot = ? AND status = 'agendado' ''',
                (appointment_date, time_slot)
            ).fetchone()

            if existing:
                flash('Este horário acabou de ser reservado por outro cliente. Por favor, escolha outro.', 'danger')
                return redirect(url_for('agendar'))

            conn.execute('''
                INSERT INTO appointments (client_id, service_id, appointment_date, time_slot, status, notes)
                VALUES (?, ?, ?, ?, 'agendado', ?)
            ''', (client_id, service_id, appointment_date, time_slot, notes))
            conn.commit()

            flash(
                f'Agendamento confirmado com sucesso para {format_date_br(appointment_date)} às {time_slot}h!',
                'success'
            )
            return redirect(url_for('meus_agendamentos'))

    return render_template('agendar.html', services=services)


@app.route('/meus-agendamentos')
@login_required
def meus_agendamentos():
    client_id = session['user_id']
    with db.get_db() as conn:
        appointments = conn.execute('''
            SELECT a.*, s.name as service_name, s.price as service_price, s.duration_minutes
            FROM appointments a
            JOIN services s ON a.service_id = s.id
            WHERE a.client_id = ?
            ORDER BY a.appointment_date DESC, a.time_slot DESC
        ''', (client_id,)).fetchall()
    return render_template('meus_agendamentos.html', appointments=appointments)


@app.route('/cancelar-agendamento/<int:appt_id>', methods=['POST'])
@login_required
def cancelar_agendamento(appt_id):
    with db.get_db() as conn:
        appt = conn.execute('SELECT * FROM appointments WHERE id = ?', (appt_id,)).fetchone()

        if not appt:
            flash('Agendamento não encontrado.', 'danger')
            return redirect(url_for('meus_agendamentos'))

        if session.get('role') == 'cliente' and appt['client_id'] != session['user_id']:
            flash('Você não tem permissão para cancelar este agendamento.', 'danger')
            return redirect(url_for('meus_agendamentos'))

        conn.execute("UPDATE appointments SET status = 'cancelado' WHERE id = ?", (appt_id,))
        conn.commit()

    flash('Agendamento cancelado com sucesso.', 'info')
    if session.get('role') == 'dono':
        return redirect(url_for('dono_dashboard'))
    if session.get('role') == 'tecnico':
        return redirect(url_for('tecnico_agendamentos'))
    return redirect(url_for('meus_agendamentos'))


# ==========================================
# DONO DA BARBEARIA ROUTES
# ==========================================
@app.route('/dono/dashboard')
@role_required(['dono', 'tecnico'])
def dono_dashboard():
    selected_date = request.args.get('date', date.today().strftime('%Y-%m-%d'))
    if not _is_valid_date(selected_date):
        selected_date = date.today().strftime('%Y-%m-%d')

    with db.get_db() as conn:
        day_appointments = conn.execute('''
            SELECT a.*,
                   COALESCE(u.name, 'Cliente Presencial') as client_name,
                   COALESCE(u.phone, '') as client_phone,
                   COALESCE(u.email, '') as client_email,
                   COALESCE(s.name, 'Serviço da Barbearia') as service_name,
                   COALESCE(s.price, 45.0) as service_price,
                   COALESCE(s.duration_minutes, 30) as duration_minutes
            FROM appointments a
            LEFT JOIN users u ON a.client_id = u.id
            LEFT JOIN services s ON a.service_id = s.id
            WHERE a.appointment_date = ?
            ORDER BY a.time_slot ASC
        ''', (selected_date,)).fetchall()

        all_upcoming = conn.execute('''
            SELECT a.*,
                   COALESCE(u.name, 'Cliente Presencial') as client_name,
                   COALESCE(u.phone, '') as client_phone,
                   COALESCE(u.email, '') as client_email,
                   COALESCE(s.name, 'Serviço da Barbearia') as service_name,
                   COALESCE(s.price, 45.0) as service_price,
                   COALESCE(s.duration_minutes, 30) as duration_minutes
            FROM appointments a
            LEFT JOIN users u ON a.client_id = u.id
            LEFT JOIN services s ON a.service_id = s.id
            ORDER BY a.appointment_date DESC, a.time_slot ASC
        ''').fetchall()

        today_str = date.today().strftime('%Y-%m-%d')
        stats = {
            'today_count': conn.execute(
                "SELECT COUNT(*) FROM appointments WHERE appointment_date = ? AND status = 'agendado'",
                (today_str,)
            ).fetchone()[0],
            'today_revenue': conn.execute('''
                SELECT COALESCE(SUM(s.price), 0)
                FROM appointments a
                JOIN services s ON a.service_id = s.id
                WHERE a.appointment_date = ? AND a.status IN ('agendado', 'concluido')
            ''', (today_str,)).fetchone()[0],
            'total_clients': conn.execute(
                "SELECT COUNT(*) FROM users WHERE role = 'cliente'"
            ).fetchone()[0],
        }

        services = conn.execute('SELECT * FROM services WHERE is_active = 1 ORDER BY price ASC').fetchall()
        clients = conn.execute("SELECT id, name, phone FROM users WHERE role = 'cliente' ORDER BY name ASC").fetchall()

    day_slots_data = db.get_day_availability(selected_date)

    return render_template(
        'dono_dashboard.html',
        selected_date=selected_date,
        day_appointments=day_appointments,
        all_upcoming=all_upcoming,
        day_slots=day_slots_data,
        stats=stats,
        services=services,
        clients=clients
    )


@app.route('/dono/toggle-horario', methods=['POST'])
@role_required(['dono', 'tecnico'])
def dono_toggle_horario():
    """Alterna se o Dono vai trabalhar ou não no horário específico."""
    date_str = request.form.get('date_str', '').strip()
    time_slot = request.form.get('time_slot', '').strip()
    try:
        new_status = _parse_int(request.form.get('is_available', 1), min_val=0, max_val=1)
    except (ValueError, TypeError):
        new_status = 1

    if not _is_valid_date(date_str) or not _is_valid_time(time_slot):
        flash('Data ou horário inválido.', 'danger')
        return redirect(url_for('dono_dashboard'))

    with db.get_db() as conn:
        conn.execute('''
            INSERT INTO barber_availability (date_str, time_slot, is_available)
            VALUES (?, ?, ?)
            ON CONFLICT(date_str, time_slot) DO UPDATE SET is_available = excluded.is_available
        ''', (date_str, time_slot, new_status))
        conn.commit()

    status_txt = "disponível para trabalho" if new_status == 1 else "bloqueado (folga/pausa)"
    flash(f'Horário {time_slot}h em {format_date_br(date_str)} marcado como {status_txt}.', 'success')
    return redirect(url_for('dono_dashboard', date=date_str))


@app.route('/dono/acoes-lote-horarios', methods=['POST'])
@role_required(['dono', 'tecnico'])
def dono_acoes_lote_horarios():
    """Ações em massa para o dia: liberar tudo, folga o dia todo, ou pausar almoço."""
    date_str = request.form.get('date_str', '').strip()
    action = request.form.get('action', '').strip()
    if not _is_valid_date(date_str):
        flash('Data inválida.', 'danger')
        return redirect(url_for('dono_dashboard'))

    slots = db.get_day_slots()

    with db.get_db() as conn:
        if action == 'liberar_tudo':
            for s in slots:
                conn.execute('''
                    INSERT INTO barber_availability (date_str, time_slot, is_available)
                    VALUES (?, ?, 1)
                    ON CONFLICT(date_str, time_slot) DO UPDATE SET is_available = 1
                ''', (date_str, s))
            flash(f'Todos os horários de {format_date_br(date_str)} foram abertos para agendamento!', 'success')

        elif action == 'bloquear_tudo':
            for s in slots:
                conn.execute('''
                    INSERT INTO barber_availability (date_str, time_slot, is_available)
                    VALUES (?, ?, 0)
                    ON CONFLICT(date_str, time_slot) DO UPDATE SET is_available = 0
                ''', (date_str, s))
            flash(f'Dia {format_date_br(date_str)} marcado como FOLGA (todos os horários bloqueados).', 'info')

        elif action == 'bloquear_almoco':
            lunch_slots = [s for s in slots if '12:00' <= s < '13:30']
            for s in lunch_slots:
                conn.execute('''
                    INSERT INTO barber_availability (date_str, time_slot, is_available)
                    VALUES (?, ?, 0)
                    ON CONFLICT(date_str, time_slot) DO UPDATE SET is_available = 0
                ''', (date_str, s))
            flash(f'Intervalo de almoço (12:00 - 13:30) bloqueado para {format_date_br(date_str)}.', 'success')

        conn.commit()
    return redirect(url_for('dono_dashboard', date=date_str))


@app.route('/dono/marcar-status/<int:appt_id>', methods=['POST'])
@role_required(['dono', 'tecnico'])
def dono_marcar_status(appt_id):
    new_status = request.form.get('status', '').strip()
    if new_status not in VALID_APPT_STATUSES:
        flash('Status inválido.', 'danger')
        return redirect(url_for('dono_dashboard'))

    with db.get_db() as conn:
        conn.execute('UPDATE appointments SET status = ? WHERE id = ?', (new_status, appt_id))
        conn.commit()

    flash(f'Agendamento atualizado para "{new_status.capitalize()}".', 'success')
    return redirect(request.referrer or url_for('dono_dashboard'))


@app.route('/dono/agendamento-manual', methods=['POST'])
@role_required(['dono', 'tecnico'])
def dono_agendamento_manual():
    """Permite ao Dono (ou Técnico) agendar um cliente presencial ou por telefone."""
    client_id = request.form.get('client_id')
    service_id = request.form.get('service_id')
    date_str = request.form.get('appointment_date', '').strip()
    time_slot = request.form.get('time_slot', '').strip()
    notes = request.form.get('notes', '').strip() or 'Agendado presencialmente na barbearia'

    if not client_id or not service_id or not _is_valid_date(date_str) or not _is_valid_time(time_slot):
        flash('Dados de agendamento inválidos.', 'danger')
        return redirect(url_for('dono_dashboard'))

    with db.get_db() as conn:
        client_ok = conn.execute('SELECT id FROM users WHERE id = ?', (client_id,)).fetchone()
        service_ok = conn.execute('SELECT id FROM services WHERE id = ?', (service_id,)).fetchone()
        if not client_ok or not service_ok:
            flash('Cliente ou serviço não encontrado.', 'danger')
            return redirect(url_for('dono_dashboard', date=date_str))

        existing = conn.execute(
            "SELECT id FROM appointments WHERE appointment_date = ? AND time_slot = ? AND status = 'agendado'",
            (date_str, time_slot)
        ).fetchone()

        if existing:
            flash(f'O horário {time_slot} já está ocupado por outro cliente.', 'danger')
            return redirect(url_for('dono_dashboard', date=date_str))

        conn.execute('''
            INSERT INTO barber_availability (date_str, time_slot, is_available)
            VALUES (?, ?, 1)
            ON CONFLICT(date_str, time_slot) DO UPDATE SET is_available = 1
        ''', (date_str, time_slot))

        conn.execute('''
            INSERT INTO appointments (client_id, service_id, appointment_date, time_slot, status, notes)
            VALUES (?, ?, ?, ?, 'agendado', ?)
        ''', (client_id, service_id, date_str, time_slot, notes))
        conn.commit()

    flash('Agendamento manual inserido com sucesso!', 'success')
    return redirect(url_for('dono_dashboard', date=date_str))


# ==========================================
# TÉCNICO ROUTES (SuperAdmin)
# ==========================================
@app.route('/tecnico/dashboard')
@role_required(['tecnico'])
def tecnico_dashboard():
    with db.get_db() as conn:
        users_count = conn.execute('SELECT COUNT(*) FROM users').fetchone()[0]
        appointments_count = conn.execute('SELECT COUNT(*) FROM appointments').fetchone()[0]
        services_count = conn.execute('SELECT COUNT(*) FROM services').fetchone()[0]

        recent_users = conn.execute('SELECT * FROM users ORDER BY id DESC LIMIT 5').fetchall()
        recent_appts = conn.execute('''
            SELECT a.*,
                   COALESCE(u.name, 'Cliente Presencial') as client_name,
                   COALESCE(s.name, 'Serviço da Barbearia') as service_name
            FROM appointments a
            LEFT JOIN users u ON a.client_id = u.id
            LEFT JOIN services s ON a.service_id = s.id
            ORDER BY a.id DESC LIMIT 5
        ''').fetchall()

    return render_template(
        'tecnico_dashboard.html',
        users_count=users_count,
        appointments_count=appointments_count,
        services_count=services_count,
        recent_users=recent_users,
        recent_appts=recent_appts
    )


@app.route('/tecnico/usuarios', methods=['GET', 'POST'])
@role_required(['tecnico'])
def tecnico_usuarios():
    with db.get_db() as conn:
        if request.method == 'POST':
            action = request.form.get('action')

            if action == 'create':
                name = request.form.get('name', '').strip()
                email = request.form.get('email', '').strip().lower()
                phone = request.form.get('phone', '').strip()
                password = request.form.get('password', '').strip()
                role = request.form.get('role', 'cliente')

                if not name or not email or not password or role not in VALID_ROLES:
                    flash('Preencha todos os campos obrigatórios corretamente.', 'warning')
                elif conn.execute('SELECT id FROM users WHERE LOWER(email) = ?', (email,)).fetchone():
                    flash('Este e-mail já está em uso.', 'danger')
                else:
                    conn.execute('''
                        INSERT INTO users (name, email, phone, password_hash, role)
                        VALUES (?, ?, ?, ?, ?)
                    ''', (name, email, phone, generate_password_hash(password), role))
                    conn.commit()
                    flash(f'Usuário {name} ({role}) cadastrado com sucesso!', 'success')

            elif action == 'edit':
                user_id = request.form.get('user_id')
                name = request.form.get('name', '').strip()
                email = request.form.get('email', '').strip().lower()
                phone = request.form.get('phone', '').strip()
                role = request.form.get('role', 'cliente')
                new_password = request.form.get('password', '').strip()

                if not name or not email or role not in VALID_ROLES:
                    flash('Nome, e-mail e cargo são obrigatórios.', 'warning')
                else:
                    try:
                        if new_password:
                            conn.execute('''
                                UPDATE users
                                SET name = ?, email = ?, phone = ?, role = ?, password_hash = ?
                                WHERE id = ?
                            ''', (name, email, phone, role, generate_password_hash(new_password), user_id))
                        else:
                            conn.execute('''
                                UPDATE users
                                SET name = ?, email = ?, phone = ?, role = ?
                                WHERE id = ?
                            ''', (name, email, phone, role, user_id))
                        conn.commit()
                        flash(f'Dados do usuário {name} atualizados com sucesso!', 'success')
                    except sqlite3.IntegrityError:
                        flash('Este e-mail já pertence a outro usuário.', 'danger')

            elif action == 'delete':
                try:
                    user_id = int(request.form.get('user_id', 0))
                except (ValueError, TypeError):
                    user_id = 0

                if user_id == session.get('user_id'):
                    flash('Você não pode excluir a sua própria conta logada de Técnico.', 'danger')
                elif user_id > 0:
                    conn.execute('DELETE FROM users WHERE id = ?', (user_id,))
                    conn.commit()
                    flash('Usuário removido do sistema.', 'info')

            return redirect(url_for('tecnico_usuarios'))

        users = conn.execute('SELECT * FROM users ORDER BY id ASC').fetchall()
    return render_template('tecnico_users.html', users=users)


@app.route('/tecnico/servicos', methods=['GET', 'POST'])
@role_required(['tecnico'])
def tecnico_servicos():
    with db.get_db() as conn:
        if request.method == 'POST':
            action = request.form.get('action')

            if action in ('create', 'edit'):
                name = request.form.get('name', '').strip()
                description = request.form.get('description', '').strip()
                icon = request.form.get('icon', 'scissors')
                is_active = 1 if request.form.get('is_active') == 'on' else 0

                try:
                    price = _parse_price(request.form.get('price', 0))
                    duration = _parse_int(request.form.get('duration_minutes', 30), min_val=5, max_val=360)
                except (ValueError, TypeError):
                    flash('Preço ou duração inválidos. Verifique os valores informados.', 'danger')
                    return redirect(url_for('tecnico_servicos'))

                if not name:
                    flash('O nome do serviço é obrigatório.', 'warning')
                    return redirect(url_for('tecnico_servicos'))

                if action == 'create':
                    conn.execute('''
                        INSERT INTO services (name, description, price, duration_minutes, icon, is_active)
                        VALUES (?, ?, ?, ?, ?, ?)
                    ''', (name, description, price, duration, icon, is_active))
                    conn.commit()
                    flash(f'Serviço "{name}" criado com sucesso!', 'success')
                else:
                    service_id = request.form.get('service_id')
                    conn.execute('''
                        UPDATE services
                        SET name = ?, description = ?, price = ?, duration_minutes = ?, icon = ?, is_active = ?
                        WHERE id = ?
                    ''', (name, description, price, duration, icon, is_active, service_id))
                    conn.commit()
                    flash(f'Serviço "{name}" atualizado com sucesso!', 'success')

            elif action == 'delete':
                service_id = request.form.get('service_id')
                conn.execute('DELETE FROM services WHERE id = ?', (service_id,))
                conn.commit()
                flash('Serviço excluído do sistema.', 'info')

            return redirect(url_for('tecnico_servicos'))

        services = conn.execute('SELECT * FROM services ORDER BY id ASC').fetchall()
    return render_template('tecnico_services.html', services=services)


@app.route('/tecnico/agendamentos', methods=['GET', 'POST'])
@role_required(['tecnico'])
def tecnico_agendamentos():
    with db.get_db() as conn:
        if request.method == 'POST':
            action = request.form.get('action')

            if action == 'edit':
                appt_id = request.form.get('appt_id')
                client_id = request.form.get('client_id')
                service_id = request.form.get('service_id')
                appointment_date = request.form.get('appointment_date', '').strip()
                time_slot = request.form.get('time_slot', '').strip()
                status = request.form.get('status', '').strip()
                notes = request.form.get('notes', '').strip()

                if not _is_valid_date(appointment_date) or not _is_valid_time(time_slot) or status not in VALID_APPT_STATUSES:
                    flash('Dados do agendamento inválidos.', 'danger')
                else:
                    conn.execute('''
                        UPDATE appointments
                        SET client_id = ?, service_id = ?, appointment_date = ?, time_slot = ?, status = ?, notes = ?
                        WHERE id = ?
                    ''', (client_id, service_id, appointment_date, time_slot, status, notes, appt_id))
                    conn.commit()
                    flash('Agendamento editado com sucesso pelo Técnico!', 'success')

            elif action == 'delete':
                appt_id = request.form.get('appt_id')
                conn.execute('DELETE FROM appointments WHERE id = ?', (appt_id,))
                conn.commit()
                flash('Agendamento excluído definitivamente!', 'info')

            return redirect(url_for('tecnico_agendamentos'))

        appointments = conn.execute('''
            SELECT a.*,
                   COALESCE(u.name, 'Cliente Presencial') as client_name,
                   COALESCE(u.phone, '') as client_phone,
                   COALESCE(u.email, '') as client_email,
                   COALESCE(s.name, 'Serviço da Barbearia') as service_name,
                   COALESCE(s.price, 45.0) as service_price
            FROM appointments a
            LEFT JOIN users u ON a.client_id = u.id
            LEFT JOIN services s ON a.service_id = s.id
            ORDER BY a.appointment_date DESC, a.time_slot DESC
        ''').fetchall()

        clients = conn.execute("SELECT id, name FROM users WHERE role = 'cliente' ORDER BY name ASC").fetchall()
        services = conn.execute('SELECT id, name, price FROM services ORDER BY name ASC').fetchall()
        slots = db.get_day_slots()

    return render_template(
        'tecnico_appointments.html',
        appointments=appointments,
        clients=clients,
        services=services,
        slots=slots
    )


@app.route('/tecnico/configuracoes', methods=['GET', 'POST'])
@role_required(['tecnico'])
def tecnico_configuracoes():
    if request.method == 'POST':
        action = request.form.get('action')

        if action == 'save_settings':
            start_hour = request.form.get('start_hour', '08:00').strip()
            end_hour = request.form.get('end_hour', '19:00').strip()
            slot_interval = request.form.get('slot_interval', '30').strip()

            if not _is_valid_time(start_hour) or not _is_valid_time(end_hour):
                flash('Informe horários válidos no formato HH:MM (ex: 08:00 e 19:00).', 'danger')
                return redirect(url_for('tecnico_configuracoes'))

            if start_hour >= end_hour:
                flash('O horário inicial deve ser menor que o horário final.', 'danger')
                return redirect(url_for('tecnico_configuracoes'))

            try:
                interval_int = _parse_int(slot_interval, min_val=10, max_val=120)
            except (ValueError, TypeError):
                flash('Intervalo inválido. Use um valor entre 10 e 120 minutos.', 'danger')
                return redirect(url_for('tecnico_configuracoes'))

            keys = [
                'shop_name', 'shop_slogan', 'shop_phone',
                'shop_address', 'instagram', 'banner_notice'
            ]
            for k in keys:
                db.set_setting(k, request.form.get(k, '').strip())
            db.set_setting('start_hour', start_hour)
            db.set_setting('end_hour', end_hour)
            db.set_setting('slot_interval', str(interval_int))

            flash('Configurações do sistema atualizadas com sucesso!', 'success')

        elif action == 'reset_database':
            db.init_db(force_reseed=True)
            flash('Banco de dados restaurado aos padrões de fábrica com sucesso!', 'warning')

        return redirect(url_for('tecnico_configuracoes'))

    settings = db.get_all_settings()
    return render_template('tecnico_settings.html', settings=settings)


# ==========================================
# API JSON ROUTES
# ==========================================
@app.route('/api/slots')
def api_slots():
    """Retorna disponibilidade dos horários para uma data."""
    date_str = request.args.get('date', date.today().strftime('%Y-%m-%d'))
    if not _is_valid_date(date_str):
        return jsonify({'error': 'Data inválida', 'slots': []}), 400

    slots_data = db.get_day_availability(date_str)
    is_admin = session.get('role') in ['dono', 'tecnico']

    sanitized = []
    for s in slots_data:
        item = {
            'time_slot': s['time_slot'],
            'is_working': s['is_working'],
            'is_booked': s['is_booked'],
            'is_past': s['is_past'],
            'can_book': s['can_book'],
        }
        if is_admin and s['appointment']:
            item['appointment_id'] = s['appointment']['id']
            item['client_id'] = s['appointment']['client_id']
            item['client_name'] = s['appointment'].get('client_name', '')
            item['service_name'] = s['appointment'].get('service_name', '')
            item['client_phone'] = s['appointment'].get('client_phone', '')
            item['service_price'] = s['appointment'].get('service_price', 0)
        sanitized.append(item)

    return jsonify({'date': date_str, 'slots': sanitized})


# ==========================================
# ERROR HANDLERS
# ==========================================
@app.errorhandler(403)
def forbidden(_error):
    return render_template(
        'error.html',
        code=403,
        title='Sessão Expirada ou Ação Bloqueada',
        message='Por segurança, recarregue a página e tente novamente.'
    ), 403


@app.errorhandler(404)
def page_not_found(_error):
    return render_template(
        'error.html',
        code=404,
        title='Página Não Encontrada',
        message='O endereço que você procurou não existe ou foi movido.'
    ), 404


@app.errorhandler(500)
def internal_error(_error):
    return render_template(
        'error.html',
        code=500,
        title='Erro Interno do Servidor',
        message='Ocorreu um erro inesperado. Tente novamente em instantes.'
    ), 500


if __name__ == '__main__':
    print("Iniciando Vintage Royal Barber Web Server em http://127.0.0.1:5000 ...")
    app.run(host='0.0.0.0', port=5000, debug=True)
