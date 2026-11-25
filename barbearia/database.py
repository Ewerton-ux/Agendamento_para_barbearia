import os
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from werkzeug.security import generate_password_hash

DB_PATH = os.path.join(os.path.dirname(__file__), 'barbearia.db')

DEFAULT_SLOTS = [
    "08:00", "08:30", "09:00", "09:30", "10:00", "10:30",
    "11:00", "11:30", "12:00", "12:30", "13:00", "13:30",
    "14:00", "14:30", "15:00", "15:30", "16:00", "16:30",
    "17:00", "17:30", "18:00", "18:30", "19:00"
]


def get_db_connection():
    """Abre uma conexão SQLite com Row factory e chaves estrangeiras habilitadas."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys = ON')
    return conn


@contextmanager
def get_db():
    """Context manager que garante o fechamento da conexão SQLite."""
    conn = get_db_connection()
    try:
        yield conn
    finally:
        conn.close()


def init_db(force_reseed=False):
    """Inicializa o schema do banco de dados e realiza o seed inicial se necessário."""
    with get_db() as conn:
        cursor = conn.cursor()

        # Tabela de Usuários
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            phone TEXT,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('cliente', 'dono', 'tecnico')),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        ''')

        # Tabela de Serviços
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS services (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT,
            price REAL NOT NULL,
            duration_minutes INTEGER NOT NULL DEFAULT 30,
            icon TEXT DEFAULT 'scissors',
            is_active INTEGER DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        ''')

        # Tabela de Agendamentos
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS appointments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            client_id INTEGER NOT NULL,
            service_id INTEGER NOT NULL,
            appointment_date TEXT NOT NULL,
            time_slot TEXT NOT NULL,
            status TEXT DEFAULT 'agendado' CHECK(status IN ('agendado', 'concluido', 'cancelado')),
            notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (client_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (service_id) REFERENCES services(id) ON DELETE CASCADE
        )
        ''')

        # Tabela de Disponibilidade do Dono
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS barber_availability (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date_str TEXT NOT NULL,
            time_slot TEXT NOT NULL,
            is_available INTEGER NOT NULL DEFAULT 1,
            UNIQUE(date_str, time_slot)
        )
        ''')

        # Tabela de Configurações Gerais do Sistema
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
        ''')

        # Índices para consultas frequentes
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_appointments_date_status ON appointments(appointment_date, status)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_appointments_client ON appointments(client_id)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_availability_date ON barber_availability(date_str)')

        conn.commit()

        user_count = cursor.execute('SELECT COUNT(*) FROM users').fetchone()[0]

        if user_count == 0 or force_reseed:
            if force_reseed:
                cursor.execute('DELETE FROM appointments')
                cursor.execute('DELETE FROM barber_availability')
                cursor.execute('DELETE FROM services')
                cursor.execute('DELETE FROM users')
                cursor.execute('DELETE FROM settings')
                conn.commit()

            users_seed = [
                (
                    'Ewerton Técnico',
                    'tecnico@barbearia.com',
                    '(11) 99999-0001',
                    generate_password_hash('admin123'),
                    'tecnico'
                ),
                (
                    'Carlos Silva (Dono & Barbeiro Chefe)',
                    'dono@barbearia.com',
                    '(11) 98888-0002',
                    generate_password_hash('dono123'),
                    'dono'
                ),
                (
                    'Lucas Oliveira (Cliente)',
                    'cliente@barbearia.com',
                    '(11) 97777-0003',
                    generate_password_hash('cliente123'),
                    'cliente'
                ),
                (
                    'Gabriel Souza',
                    'gabriel@cliente.com',
                    '(11) 96666-0004',
                    generate_password_hash('cliente123'),
                    'cliente'
                )
            ]
            cursor.executemany('''
                INSERT INTO users (name, email, phone, password_hash, role)
                VALUES (?, ?, ?, ?, ?)
            ''', users_seed)

            services_seed = [
                ('Corte Degradê / Fade Clássico', 'Degradê na navalha ou máquina, alinhamento térmico e finalização pomada premium.', 45.0, 30, 'scissors', 1),
                ('Barba Terapia com Toalha Quente', 'Vapor de ozônio, toalha quente aromática, massagem facial e navalhete de precisão.', 40.0, 30, 'sparkles', 1),
                ('Combo Imperial: Cabelo + Barba', 'Corte completo estilizado + barba terapia com toalha quente e acabamento perfeito.', 75.0, 60, 'crown', 1),
                ('Acabamento / Pezinho & Alinhamento', 'Limpeza de pescoço, costeletas e acabamento de contorno rápido e afiado.', 25.0, 30, 'zap', 1),
                ('Sobrancelha na Navalha', 'Design alinhado masculino na lâmina e higienização.', 18.0, 30, 'eye', 1),
                ('Platinado / Nevou Vip', 'Descoloração global profissional com matização e reconstrução capilar intensiva.', 130.0, 60, 'flame', 1)
            ]
            cursor.executemany('''
                INSERT INTO services (name, description, price, duration_minutes, icon, is_active)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', services_seed)

            settings_seed = [
                ('shop_name', 'Vintage Royal Barber Club'),
                ('shop_slogan', 'Estilo, Elegância e Tradição para o Homem Moderno'),
                ('shop_phone', '(11) 98888-0002'),
                ('shop_address', 'Av. Paulista, 1578 - Bela Vista, São Paulo - SP'),
                ('instagram', '@vintageroyalbarber'),
                ('start_hour', '08:00'),
                ('end_hour', '19:00'),
                ('slot_interval', '30'),
                ('banner_notice', 'Bem-vindo ao sistema de agendamento online! Escolha seu horário com comodidade.')
            ]
            cursor.executemany('''
                INSERT OR REPLACE INTO settings (key, value)
                VALUES (?, ?)
            ''', settings_seed)

            client_ids = [r[0] for r in cursor.execute("SELECT id FROM users WHERE role = 'cliente' ORDER BY id ASC").fetchall()]
            service_ids = [r[0] for r in cursor.execute("SELECT id FROM services ORDER BY id ASC").fetchall()]

            today = date.today().strftime('%Y-%m-%d')
            tomorrow = (date.today() + timedelta(days=1)).strftime('%Y-%m-%d')

            c1 = client_ids[0] if client_ids else 1
            c2 = client_ids[1] if len(client_ids) > 1 else c1
            s1 = service_ids[0] if service_ids else 1
            s2 = service_ids[1] if len(service_ids) > 1 else s1

            appointments_seed = [
                (c1, s1, today, '09:30', 'agendado', 'Degradê zero nas laterais'),
                (c2, s2, today, '14:00', 'agendado', 'Manter formato lenhador'),
                (c1, s1, tomorrow, '10:00', 'agendado', 'Combo completo antes da reunião')
            ]
            cursor.executemany('''
                INSERT INTO appointments (client_id, service_id, appointment_date, time_slot, status, notes)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', appointments_seed)

            conn.commit()


def get_setting(key, default=''):
    with get_db() as conn:
        row = conn.execute('SELECT value FROM settings WHERE key = ?', (key,)).fetchone()
        return row['value'] if row else default


def get_all_settings():
    with get_db() as conn:
        rows = conn.execute('SELECT key, value FROM settings').fetchall()
        return {row['key']: row['value'] for row in rows}


def set_setting(key, value):
    with get_db() as conn:
        conn.execute('INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)', (key, value))
        conn.commit()


def get_day_slots():
    """
    Gera dinamicamente os horários entre start_hour e end_hour usando slot_interval
    das configurações do sistema, com fallback seguro para DEFAULT_SLOTS.
    """
    settings = get_all_settings()
    start_str = settings.get('start_hour', '08:00')
    end_str = settings.get('end_hour', '19:00')
    interval_str = settings.get('slot_interval', '30')

    try:
        start_dt = datetime.strptime(start_str.strip(), '%H:%M')
        end_dt = datetime.strptime(end_str.strip(), '%H:%M')
        interval = int(interval_str)
        if interval < 10 or interval > 120 or end_dt <= start_dt:
            return list(DEFAULT_SLOTS)

        slots = []
        current = start_dt
        while current <= end_dt:
            slots.append(current.strftime('%H:%M'))
            current += timedelta(minutes=interval)
        return slots or list(DEFAULT_SLOTS)
    except (ValueError, TypeError):
        return list(DEFAULT_SLOTS)


def get_day_availability(date_str):
    """
    Retorna o status de cada slot para uma determinada data.
    Combina disponibilidade configurada pelo Dono, agendamentos ativos e
    verificação de horário já passado (para a data atual).
    """
    slots = get_day_slots()
    now = datetime.now()
    today_str = now.strftime('%Y-%m-%d')
    current_time_str = now.strftime('%H:%M')

    with get_db() as conn:
        overrides = conn.execute(
            'SELECT time_slot, is_available FROM barber_availability WHERE date_str = ?',
            (date_str,)
        ).fetchall()
        override_map = {row['time_slot']: bool(row['is_available']) for row in overrides}

        booked = conn.execute(
            '''SELECT a.time_slot, a.id, a.client_id, a.service_id, a.status, a.notes,
                      COALESCE(u.name, 'Cliente Presencial') as client_name,
                      COALESCE(u.phone, '') as client_phone,
                      COALESCE(s.name, 'Serviço da Barbearia') as service_name,
                      COALESCE(s.price, 45.0) as service_price,
                      COALESCE(s.duration_minutes, 30) as duration_minutes
               FROM appointments a
               LEFT JOIN users u ON a.client_id = u.id
               LEFT JOIN services s ON a.service_id = s.id
               WHERE a.appointment_date = ? AND a.status = 'agendado' ''',
            (date_str,)
        ).fetchall()
        booked_map = {row['time_slot']: dict(row) for row in booked}

    result = []
    for slot in slots:
        is_working = override_map.get(slot, True)
        is_booked = slot in booked_map
        appt_info = booked_map.get(slot)
        is_past = (date_str < today_str) or (date_str == today_str and slot <= current_time_str)

        result.append({
            'time_slot': slot,
            'is_working': is_working,
            'is_booked': is_booked,
            'is_past': is_past,
            'appointment': appt_info,
            'can_book': is_working and (not is_booked) and (not is_past)
        })

    return result


if __name__ == '__main__':
    init_db()
    print("Banco de dados da barbearia inicializado com sucesso!")
