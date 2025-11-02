import os
from flask import Flask, render_template, request, redirect, url_for, session, jsonify, flash
import mysql.connector
from mysql.connector import Error
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv
from functools import wraps


load_dotenv()  # loads .env

app = Flask(__name__)

UPLOAD_FOLDER = os.path.join('static', 'uploads')
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# Create uploads folder if not exists
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

app.secret_key = os.getenv('SECRET_KEY') or 'dev_secret'

DB_CONFIG = {
    'host': os.getenv('DB_HOST', 'localhost'),
    'user': os.getenv('DB_USER', 'root'),
    'password': os.getenv('DB_PASSWORD', ''),
    'database': os.getenv('DB_NAME', 'election_db'),
    'auth_plugin': 'mysql_native_password'
}

def get_db_connection():
    conn = mysql.connector.connect(**DB_CONFIG)
    return conn

# Decorator to require admin login
def admin_required(f):
    @wraps(f)
    def wrapped(*args, **kwargs):
        if 'user' not in session or session.get('role') != 'admin':
            flash("Admin login required", "danger")
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return wrapped

@app.route('/')
def index():
    # show map + constituency list
    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)
    cur.execute("SELECT constituency_id, name, district, voters_registered FROM constituency ORDER BY name")
    constituencies = cur.fetchall()
    cur.close()
    conn.close()
    return render_template('index.html', constituencies=constituencies)

@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        conn = get_db_connection()
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT * FROM users WHERE username = %s", (username,))
        user = cur.fetchone()
        cur.close()
        conn.close()
        if user and check_password_hash(user['password_hash'], password):
            session['user'] = user['username']
            session['role'] = user['role']
            flash("Logged in successfully", "success")
            if user['role'] == 'admin':
                return redirect(url_for('admin_dashboard'))
            else:
                return redirect(url_for('index'))
        else:
            flash("Invalid credentials", "danger")
            return render_template('login.html')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

# API: list constituencies (json)
@app.route('/api/constituencies')
def api_constituencies():
    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)
    cur.execute("SELECT constituency_id, name, district, voters_registered FROM constituency ORDER BY name")
    data = cur.fetchall()
    cur.close()
    conn.close()
    return jsonify(data)

# API: constituency details (candidates list, with aggregated fields)
@app.route('/api/constituency/<int:cid>')
def api_constituency(cid):
    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)
    query = """
      SELECT ca.candidate_id, ca.name, ca.education, p.party_name,
        IFNULL(a.total_assets,0) AS total_assets,
        (SELECT COUNT(*) FROM criminal_case cc WHERE cc.candidate_id = ca.candidate_id) AS total_cases,
        (SELECT IFNULL(SUM(CASE WHEN severity='Severe' THEN 3 WHEN severity='Moderate' THEN 2 ELSE 1 END),0)
           FROM criminal_case cc WHERE cc.candidate_id = ca.candidate_id) AS risk_score
      FROM candidate ca
      LEFT JOIN party p ON ca.party_id = p.party_id
      LEFT JOIN assets a ON ca.candidate_id = a.candidate_id
      WHERE ca.constituency_id = %s
      ORDER BY ca.name;
    """
    cur.execute(query, (cid,))
    candidates = cur.fetchall()
    cur.close()
    conn.close()
    return jsonify(candidates)

# Candidate profile page
@app.route('/candidate/<int:cid>')
def candidate_profile(cid):
    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)
    cur.execute("SELECT ca.*, p.party_name, IFNULL(a.total_assets,0) AS total_assets, IFNULL(a.total_liabilities,0) AS total_liabilities FROM candidate ca LEFT JOIN party p ON ca.party_id=p.party_id LEFT JOIN assets a ON ca.candidate_id=a.candidate_id WHERE ca.candidate_id=%s", (cid,))
    candidate = cur.fetchone()
    cur.execute("SELECT * FROM criminal_case WHERE candidate_id=%s ORDER BY filing_year DESC", (cid,))
    cases = cur.fetchall()
    cur.execute("SELECT * FROM election_result WHERE candidate_id=%s ORDER BY year DESC", (cid,))
    results = cur.fetchall()
    cur.close()
    conn.close()
    return render_template('candidate_profile.html', candidate=candidate, cases=cases, results=results)

# Admin dashboard
@app.route('/admin')
@admin_required
def admin_dashboard():
    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)
    # simple stats for admin
    cur.execute("SELECT COUNT(*) AS total_candidates FROM candidate")
    total_candidates = cur.fetchone()['total_candidates']
    cur.execute("SELECT COUNT(*) AS total_cases FROM criminal_case")
    total_cases = cur.fetchone()['total_cases']
    cur.close()
    conn.close()
    return render_template('admin_dashboard.html', total_candidates=total_candidates, total_cases=total_cases)


# Admin: add candidate (with image upload, criminal cases and election results)
@app.route('/admin/add_candidate', methods=['GET', 'POST'])
@admin_required
def admin_add_candidate():
    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)

    if request.method == 'POST':
        # Candidate basic info
        name = request.form.get('name')
        age = request.form.get('age') or None
        gender = request.form.get('gender')
        education = request.form.get('education')
        party_id = request.form.get('party_id') or None
        constituency_id = request.form.get('constituency_id')
        manifesto = request.form.get('manifesto') or ''
        contact = request.form.get('contact') or ''

        # ---- Handle photo upload ----
        photo_file = request.files.get('photo')
        photo_url = ''
        if photo_file and allowed_file(photo_file.filename):
            filename = f"{name.replace(' ', '_')}_{photo_file.filename}"
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            photo_file.save(filepath)
            photo_url = f"uploads/{filename}"  # saved relative to /static/

        # Insert candidate
        cur.execute("""
          INSERT INTO candidate (name, age, gender, education, party_id, constituency_id, manifesto, photo_url, contact)
          VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """, (name, age, gender, education, party_id, constituency_id, manifesto, photo_url, contact))
        candidate_id = cur.lastrowid

        # ---- Assets ----
        total_assets = request.form.get('total_assets') or 0
        total_liabilities = request.form.get('total_liabilities') or 0
        declared_year = request.form.get('declared_year') or None
        cur.execute("""
          INSERT INTO assets (candidate_id, total_assets, total_liabilities, declared_year)
          VALUES (%s,%s,%s,%s)
        """, (candidate_id, total_assets, total_liabilities, declared_year))

        # ---- Criminal Cases ----
        case_titles = request.form.getlist('case_title[]')
        case_types = request.form.getlist('case_type[]')
        ipc_sections = request.form.getlist('ipc_sections[]')
        severities = request.form.getlist('severity[]')
        statuses = request.form.getlist('status[]')
        filing_years = request.form.getlist('filing_year[]')
        sources = request.form.getlist('source_url[]')

        for i in range(len(case_titles)):
            if case_titles[i].strip() != "":
                cur.execute("""
                  INSERT INTO criminal_case (candidate_id, case_title, case_type, ipc_sections, severity, status, filing_year, source_url)
                  VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
                """, (candidate_id, case_titles[i], case_types[i], ipc_sections[i], severities[i], statuses[i], filing_years[i] or None, sources[i]))

        # ---- Election Results ----
        years = request.form.getlist('result_year[]')
        votes = request.form.getlist('votes_received[]')
        results = request.form.getlist('result_status[]')

        for i in range(len(years)):
            if years[i].strip() != "":
                cur.execute("""
                  INSERT INTO election_result (candidate_id, year, votes_received, result)
                  VALUES (%s,%s,%s,%s)
                """, (candidate_id, years[i], votes[i] or 0, results[i]))

        conn.commit()
        flash("Candidate and related data added successfully!", "success")
        cur.close()
        conn.close()
        return redirect(url_for('admin_list_candidates'))

    # ---------- GET Request ----------
    cur.execute("SELECT party_id, party_name FROM party ORDER BY party_name")
    parties = cur.fetchall()
    cur.execute("SELECT constituency_id, name FROM constituency ORDER BY name")
    constituencies = cur.fetchall()
    cur.close()
    conn.close()
    return render_template('admin_add_candidate.html', parties=parties, constituencies=constituencies)




# Admin: list all candidates (with edit/delete options)
@app.route('/admin/candidates')
@admin_required
def admin_list_candidates():
    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)
    cur.execute("""
      SELECT c.candidate_id, c.name, c.age, c.gender, c.education,
             p.party_name, cons.name AS constituency
      FROM candidate c
      LEFT JOIN party p ON c.party_id = p.party_id
      LEFT JOIN constituency cons ON c.constituency_id = cons.constituency_id
      ORDER BY c.name
    """)
    candidates = cur.fetchall()
    cur.close()
    conn.close()
    return render_template('admin_candidates.html', candidates=candidates)

# Admin: edit a candidate
@app.route('/admin/edit_candidate/<int:cid>', methods=['GET', 'POST'])
@admin_required
def admin_edit_candidate(cid):
    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)

    # Fetch initial data
    cur.execute("SELECT * FROM candidate WHERE candidate_id=%s", (cid,))
    candidate = cur.fetchone()
    if not candidate:
        flash("Candidate not found!", "danger")
        return redirect(url_for('admin_list_candidates'))

    if request.method == 'POST':
        # Candidate basic info
        name = request.form.get('name')
        age = request.form.get('age') or None
        gender = request.form.get('gender')
        education = request.form.get('education')
        party_id = request.form.get('party_id') or None
        constituency_id = request.form.get('constituency_id')
        manifesto = request.form.get('manifesto') or ''
        contact = request.form.get('contact') or ''

        # Handle photo upload (replace old if new provided)
        photo_file = request.files.get('photo')
        photo_url = candidate['photo_url']
        if photo_file and photo_file.filename != '':
            from werkzeug.utils import secure_filename
            filename = secure_filename(photo_file.filename)
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            photo_file.save(filepath)
            photo_url = f"uploads/{filename}"

        cur.execute("""
            UPDATE candidate SET
              name=%s, age=%s, gender=%s, education=%s, party_id=%s,
              constituency_id=%s, manifesto=%s, photo_url=%s, contact=%s
            WHERE candidate_id=%s
        """, (name, age, gender, education, party_id, constituency_id, manifesto, photo_url, contact, cid))

        # --- Update assets ---
        total_assets = request.form.get('total_assets') or 0
        total_liabilities = request.form.get('total_liabilities') or 0
        declared_year = request.form.get('declared_year') or None
        cur.execute("SELECT asset_id FROM assets WHERE candidate_id=%s", (cid,))
        asset_exists = cur.fetchone()
        if asset_exists:
            cur.execute("""
                UPDATE assets SET total_assets=%s, total_liabilities=%s, declared_year=%s
                WHERE candidate_id=%s
            """, (total_assets, total_liabilities, declared_year, cid))
        else:
            cur.execute("""
                INSERT INTO assets (candidate_id, total_assets, total_liabilities, declared_year)
                VALUES (%s,%s,%s,%s)
            """, (cid, total_assets, total_liabilities, declared_year))

        # --- Update criminal cases ---
        # Clear all existing and reinsert (simpler & safer for variable number of cases)
        cur.execute("DELETE FROM criminal_case WHERE candidate_id=%s", (cid,))
        case_titles = request.form.getlist('case_title[]')
        case_types = request.form.getlist('case_type[]')
        ipc_sections = request.form.getlist('ipc_sections[]')
        severities = request.form.getlist('severity[]')
        statuses = request.form.getlist('status[]')
        filing_years = request.form.getlist('filing_year[]')
        sources = request.form.getlist('source_url[]')

        for i in range(len(case_titles)):
            if case_titles[i].strip():
                cur.execute("""
                    INSERT INTO criminal_case (candidate_id, case_title, case_type, ipc_sections, severity, status, filing_year, source_url)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
                """, (cid, case_titles[i], case_types[i], ipc_sections[i],
                      severities[i], statuses[i], filing_years[i] or None, sources[i]))

        # --- Update election results ---
        cur.execute("DELETE FROM election_result WHERE candidate_id=%s", (cid,))
        years = request.form.getlist('result_year[]')
        votes = request.form.getlist('votes_received[]')
        results = request.form.getlist('result_status[]')

        for i in range(len(years)):
            if years[i].strip():
                cur.execute("""
                    INSERT INTO election_result (candidate_id, year, votes_received, result)
                    VALUES (%s,%s,%s,%s)
                """, (cid, years[i], votes[i] or 0, results[i]))

        conn.commit()
        flash("Candidate details updated successfully!", "success")
        cur.close()
        conn.close()
        return redirect(url_for('admin_list_candidates'))

    # GET — load candidate, assets, cases, results, and dropdowns
    cur.execute("SELECT * FROM assets WHERE candidate_id=%s", (cid,))
    asset = cur.fetchone()
    cur.execute("SELECT * FROM criminal_case WHERE candidate_id=%s", (cid,))
    cases = cur.fetchall()
    cur.execute("SELECT * FROM election_result WHERE candidate_id=%s", (cid,))
    results = cur.fetchall()
    cur.execute("SELECT party_id, party_name FROM party ORDER BY party_name")
    parties = cur.fetchall()
    cur.execute("SELECT constituency_id, name FROM constituency ORDER BY name")
    constituencies = cur.fetchall()
    cur.close()
    conn.close()

    return render_template('admin_edit_candidate.html', 
                           candidate=candidate, asset=asset,
                           cases=cases, results=results,
                           parties=parties, constituencies=constituencies)


# Admin: delete a candidate
@app.route('/admin/delete_candidate/<int:cid>', methods=['POST'])
@admin_required
def admin_delete_candidate(cid):
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute("DELETE FROM assets WHERE candidate_id=%s", (cid,))
        cur.execute("DELETE FROM criminal_case WHERE candidate_id=%s", (cid,))
        cur.execute("DELETE FROM election_result WHERE candidate_id=%s", (cid,))
        cur.execute("DELETE FROM donation WHERE candidate_id=%s", (cid,))
        cur.execute("DELETE FROM candidate WHERE candidate_id=%s", (cid,))
        conn.commit()
        flash("Candidate deleted successfully!", "success")
    except Exception as e:
        conn.rollback()
        flash(f"Error deleting candidate: {str(e)}", "danger")
    finally:
        cur.close()
        conn.close()
    return redirect(url_for('admin_list_candidates'))



    # GET: show form with parties & constituencies
    cur.execute("SELECT party_id, party_name FROM party ORDER BY party_name")
    parties = cur.fetchall()
    cur.execute("SELECT constituency_id, name FROM constituency ORDER BY name")
    constituencies = cur.fetchall()
    cur.close()
    conn.close()
    return render_template('admin_add_candidate.html', parties=parties, constituencies=constituencies)

# Analytics page
@app.route('/analytics')
def analytics():
    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)

    # --- PARTY-WISE: Candidates vs Cases ---
    cur.execute("""
        SELECT 
            COALESCE(p.party_name, 'Independent') AS party_name,
            COUNT(DISTINCT c.candidate_id) AS total_candidates,
            COUNT(DISTINCT cc.candidate_id) AS with_cases
        FROM candidate c
        LEFT JOIN party p ON c.party_id = p.party_id
        LEFT JOIN criminal_case cc ON c.candidate_id = cc.candidate_id
        GROUP BY p.party_name
        ORDER BY total_candidates DESC
    """)
    party_stats = cur.fetchall()

    # --- GENDER DISTRIBUTION ---
    cur.execute("""
        SELECT 
            COALESCE(NULLIF(gender, ''), 'Not Specified') AS gender,
            COUNT(*) AS count
        FROM candidate
        GROUP BY gender
    """)
    gender_stats = cur.fetchall()

    # --- EDUCATION BACKGROUND ---
    cur.execute("""
        SELECT 
            CASE 
                WHEN education IN ('10', '10th') THEN '10th'
                WHEN education IN ('12', '12th') THEN '12th'
                WHEN education IN ('UG', 'Graduate', 'Undergraduate') THEN 'UG'
                WHEN education IN ('PG', 'Postgraduate', 'Masters') THEN 'PG'
                ELSE 'Unknown'
            END AS education,
            COUNT(*) AS count
        FROM candidate
        GROUP BY education
        ORDER BY FIELD(education, '10th', '12th', 'UG', 'PG', 'Unknown')
    """)
    education_stats = cur.fetchall()

    # --- CRIME SEVERITY ---
    cur.execute("""
        SELECT 
            COALESCE(NULLIF(severity, ''), 'Unclassified') AS severity,
            COUNT(*) AS count
        FROM criminal_case
        GROUP BY severity
    """)
    severity_stats = cur.fetchall()

    # --- RICHEST CANDIDATES ---
    cur.execute("""
        SELECT c.name, IFNULL(a.total_assets,0) AS total_assets, p.party_name
        FROM candidate c
        LEFT JOIN assets a ON a.candidate_id = c.candidate_id
        LEFT JOIN party p ON c.party_id = p.party_id
        ORDER BY a.total_assets DESC
        LIMIT 5
    """)
    richest = cur.fetchall()

    # --- MOST CRIMINAL CASES ---
    cur.execute("""
        SELECT c.name, COUNT(cc.case_id) AS total_cases, p.party_name
        FROM candidate c
        LEFT JOIN criminal_case cc ON cc.candidate_id = c.candidate_id
        LEFT JOIN party p ON c.party_id = p.party_id
        WHERE cc.case_id IS NOT NULL
        GROUP BY c.candidate_id
        ORDER BY total_cases DESC
        LIMIT 5
    """)
    most_cases = cur.fetchall()

    cur.close()
    conn.close()

    print("DEBUG:", {
        "party_stats": party_stats,
        "gender_stats": gender_stats,
        "education_stats": education_stats,
        "severity_stats": severity_stats
    })  # 👈 optional debug print

    return render_template(
        'analytics.html',
        party_stats=party_stats,
        gender_stats=gender_stats,
        education_stats=education_stats,
        severity_stats=severity_stats,
        richest=richest,
        most_cases=most_cases
    )

if __name__ == '__main__':
    app.run(debug=True)
