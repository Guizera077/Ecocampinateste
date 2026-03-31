from flask import Flask, render_template, request, redirect, url_for, Response, abort, send_from_directory
import sqlite3
import os
from datetime import datetime
from werkzeug.utils import secure_filename

USE_POSTGRES = bool(os.environ.get('DATABASE_URL'))
IS_VERCEL = os.environ.get('VERCEL') == '1'
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

if IS_VERCEL and not USE_POSTGRES:
    raise RuntimeError(
        'Defina DATABASE_URL (Postgres) no Vercel. SQLite não persiste em ambiente serverless.'
    )
SQLITE_PATH = os.path.join(BASE_DIR, 'ecocampina.db')

PH = '%s' if USE_POSTGRES else '?'
MAX_UPLOAD_MB = 4 if IS_VERCEL else 10

if USE_POSTGRES:
    import psycopg
    from psycopg.rows import dict_row

app = Flask(__name__, static_folder=os.path.join(BASE_DIR, 'public'), static_url_path='')
app.config['UPLOAD_FOLDER'] = os.path.join(BASE_DIR, 'static', 'uploads')
app.config['MAX_CONTENT_LENGTH'] = MAX_UPLOAD_MB * 1024 * 1024

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}

EXEMPLOS = [
    ('Entulho na Rua Floriano Peixoto', '🏗️ Entulho de construção',
     'Resíduo de obra depositado irregularmente na calçada há mais de duas semanas.',
     'Bairro do Catolé', 'pendente', '24/03/2025'),
    ('Lixo no Parque da Criança', '🗑️ Lixo doméstico',
     'Grande quantidade de sacos de lixo despejados próximo ao parque, causando mau cheiro.',
     'Parque da Criança', 'analise', '23/03/2025'),
    ('Descarte em córrego', '🌊 Descarte em córrego',
     'Resíduos plásticos e eletrodomésticos lançados no córrego do Bodocongó.',
     'Bodocongó', 'resolvido', '20/03/2025'),
    ('Móveis abandonados na rua', '📦 Móveis e objetos',
     'Sofá, colchão e eletrodomésticos velhos abandonados na via pública.',
     'Bairro das Nações', 'pendente', '22/03/2025'),
]


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def get_db():
    if USE_POSTGRES:
        return psycopg.connect(os.environ['DATABASE_URL'], row_factory=dict_row)
    conn = sqlite3.connect(SQLITE_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def ensure_sqlite_schema(conn):
    cols = {row[1] for row in conn.execute('PRAGMA table_info(denuncias)').fetchall()}
    if 'foto_bytes' not in cols:
        conn.execute('ALTER TABLE denuncias ADD COLUMN foto_bytes BLOB')
    if 'foto_mime' not in cols:
        conn.execute('ALTER TABLE denuncias ADD COLUMN foto_mime TEXT')


def init_db():
    conn = get_db()
    try:
        if USE_POSTGRES:
            conn.execute('''
                CREATE TABLE IF NOT EXISTS denuncias (
                    id SERIAL PRIMARY KEY,
                    titulo TEXT NOT NULL,
                    categoria TEXT NOT NULL,
                    descricao TEXT NOT NULL,
                    localizacao TEXT NOT NULL,
                    status TEXT DEFAULT 'pendente',
                    data TEXT NOT NULL,
                    foto_bytes BYTEA,
                    foto_mime TEXT
                )
            ''')
        else:
            conn.execute('''
                CREATE TABLE IF NOT EXISTS denuncias (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    titulo TEXT NOT NULL,
                    categoria TEXT NOT NULL,
                    descricao TEXT NOT NULL,
                    localizacao TEXT NOT NULL,
                    foto TEXT,
                    status TEXT DEFAULT 'pendente',
                    data TEXT NOT NULL,
                    foto_bytes BLOB,
                    foto_mime TEXT
                )
            ''')
            ensure_sqlite_schema(conn)

        count = conn.execute('SELECT COUNT(*) AS n FROM denuncias').fetchone()['n']
        if count == 0:
            if USE_POSTGRES:
                ins = f'''INSERT INTO denuncias
                    (titulo,categoria,descricao,localizacao,status,data,foto_bytes,foto_mime)
                    VALUES ({PH},{PH},{PH},{PH},{PH},{PH},NULL,NULL)'''
                with conn.cursor() as cur:
                    cur.executemany(ins, [(t, c, d, loc, st, dt) for t, c, d, loc, st, dt in EXEMPLOS])
            else:
                conn.executemany(
                    '''INSERT INTO denuncias
                       (titulo,categoria,descricao,localizacao,foto,status,data,foto_bytes,foto_mime)
                       VALUES (?,?,?,?,NULL,?,?,NULL,NULL)''',
                    [(t, c, d, loc, st, dt) for t, c, d, loc, st, dt in EXEMPLOS],
                )
        conn.commit()
    finally:
        conn.close()


def row_dict(row):
    return dict(row) if isinstance(row, dict) else {k: row[k] for k in row.keys()}


def rows_to_denuncias(rows):
    out = []
    for row in rows:
        d = row_dict(row)
        has_photo = bool(d.pop('has_photo', False))
        foto_file = d.pop('foto', None)
        foto_src = None
        if has_photo:
            foto_src = url_for('media', id=d['id'])
        elif foto_file:
            foto_src = url_for('uploaded_file', name=foto_file)
        d['foto_src'] = foto_src
        out.append(d)
    return out


@app.route('/')
def index():
    conn = get_db()
    try:
        filtro = request.args.get('filtro', 'todos')
        base = (
            'id, titulo, categoria, descricao, localizacao, status, data, '
            '(foto_bytes IS NOT NULL) AS has_photo'
        )
        if not USE_POSTGRES:
            base += ', foto'

        if filtro == 'todos':
            rows = conn.execute(f'SELECT {base} FROM denuncias ORDER BY id DESC').fetchall()
        else:
            rows = conn.execute(
                f'SELECT {base} FROM denuncias WHERE status = {PH} ORDER BY id DESC',
                (filtro,),
            ).fetchall()

        denuncias = rows_to_denuncias(rows)

        stats = {
            'total': conn.execute('SELECT COUNT(*) AS n FROM denuncias').fetchone()['n'],
            'resolvido': conn.execute(
                "SELECT COUNT(*) AS n FROM denuncias WHERE status = 'resolvido'"
            ).fetchone()['n'],
            'pendente': conn.execute(
                "SELECT COUNT(*) AS n FROM denuncias WHERE status = 'pendente'"
            ).fetchone()['n'],
        }
        return render_template('index.html', denuncias=denuncias, stats=stats, filtro=filtro)
    finally:
        conn.close()


@app.route('/media/<int:id_denuncia>')
def media(id_denuncia):
    conn = get_db()
    try:
        row = conn.execute(
            f'SELECT foto_bytes, foto_mime FROM denuncias WHERE id = {PH}',
            (id_denuncia,),
        ).fetchone()
        if not row:
            return abort(404)
        rd = dict(row) if isinstance(row, dict) else {k: row[k] for k in row.keys()}
        data = rd.get('foto_bytes')
        if not data:
            return abort(404)
        mime = rd.get('foto_mime') or 'application/octet-stream'
        return Response(bytes(data), mimetype=mime)
    finally:
        conn.close()


@app.route('/uploads/<path:name>')
def uploaded_file(name):
    if USE_POSTGRES:
        return abort(404)
    return send_from_directory(app.config['UPLOAD_FOLDER'], name)


@app.route('/nova', methods=['POST'])
def nova_denuncia():
    titulo = request.form.get('titulo', '').strip()
    categoria = request.form.get('categoria', '').strip()
    descricao = request.form.get('descricao', '').strip()
    localizacao = request.form.get('localizacao', '').strip()

    if not titulo or not descricao or not localizacao:
        return redirect(url_for('index'))

    foto_bytes = None
    foto_mime = None
    foto_file = None
    if 'foto' in request.files:
        foto = request.files['foto']
        if foto and foto.filename and allowed_file(foto.filename):
            raw = foto.read()
            if raw:
                foto_mime = foto.mimetype or 'application/octet-stream'
                if USE_POSTGRES:
                    foto_bytes = raw
                else:
                    fn = secure_filename(foto.filename)
                    ts = datetime.now().strftime('%Y%m%d%H%M%S_')
                    foto_file = ts + fn
                    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
                    with open(os.path.join(app.config['UPLOAD_FOLDER'], foto_file), 'wb') as fp:
                        fp.write(raw)

    data = datetime.now().strftime('%d/%m/%Y')
    conn = get_db()
    try:
        if USE_POSTGRES:
            conn.execute(
                f'''INSERT INTO denuncias
                    (titulo,categoria,descricao,localizacao,foto_bytes,foto_mime,status,data)
                    VALUES ({PH},{PH},{PH},{PH},{PH},{PH},{PH},{PH})''',
                (titulo, categoria, descricao, localizacao, foto_bytes, foto_mime, 'pendente', data),
            )
        else:
            conn.execute(
                '''INSERT INTO denuncias
                   (titulo,categoria,descricao,localizacao,foto,foto_bytes,foto_mime,status,data)
                   VALUES (?,?,?,?,?,NULL,NULL,?,?)''',
                (titulo, categoria, descricao, localizacao, foto_file, 'pendente', data),
            )
        conn.commit()
    finally:
        conn.close()
    return redirect(url_for('index'))


@app.route('/status/<int:id_denuncia>', methods=['POST'])
def atualizar_status(id_denuncia):
    novo_status = request.form.get('status')
    if novo_status in ('pendente', 'analise', 'resolvido'):
        conn = get_db()
        try:
            conn.execute(
                f'UPDATE denuncias SET status = {PH} WHERE id = {PH}',
                (novo_status, id_denuncia),
            )
            conn.commit()
        finally:
            conn.close()
    return redirect(url_for('index'))


@app.route('/deletar/<int:id_denuncia>', methods=['POST'])
def deletar(id_denuncia):
    conn = get_db()
    try:
        if not USE_POSTGRES:
            row = conn.execute(
                'SELECT foto FROM denuncias WHERE id = ?', (id_denuncia,)
            ).fetchone()
            if row and row['foto']:
                path = os.path.join(app.config['UPLOAD_FOLDER'], row['foto'])
                try:
                    os.remove(path)
                except OSError:
                    pass
        conn.execute(f'DELETE FROM denuncias WHERE id = {PH}', (id_denuncia,))
        conn.commit()
    finally:
        conn.close()
    return redirect(url_for('index'))


os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
init_db()

if __name__ == '__main__':
    app.run(debug=True)
