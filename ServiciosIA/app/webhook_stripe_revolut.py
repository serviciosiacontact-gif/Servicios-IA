# webhook_stripe_revolut.py
# Configured for domain: serviciosia.com
# Sender email: serviciosia@gmail.com (Servicios IA - Rápidos y eficaces)
import os, json, stripe, subprocess, smtplib, ssl
from email.message import EmailMessage
from flask import Flask, request, jsonify

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

STRIPE_SECRET_KEY = os.getenv('STRIPE_SECRET_KEY')
STRIPE_WEBHOOK_SECRET = os.getenv('STRIPE_WEBHOOK_SECRET')
UPLOADS_DIR = os.getenv('UPLOADS_DIR','/tmp/uploads')

SMTP_USER = os.getenv('SMTP_USER') or 'serviciosia@gmail.com'
SMTP_PASS = os.getenv('SMTP_PASS')

TELEGRAM_TOKEN = os.getenv('TELEGRAM_TOKEN')
TELEGRAM_CHAT_ID = os.getenv('TELEGRAM_CHAT_ID')

stripe.api_key = STRIPE_SECRET_KEY
app = Flask(__name__)
os.makedirs(UPLOADS_DIR, exist_ok=True)

def send_email_gmail(to_email, subject, body, attachments=None):
    msg = EmailMessage()
    msg['Subject'] = subject
    msg['From'] = f"Servicios IA - Rápidos y eficaces <serviciosia@gmail.com>"
    msg['To'] = to_email
    msg.set_content(body)
    if attachments:
        for path in attachments:
            try:
                with open(path, 'rb') as f:
                    data = f.read()
                msg.add_attachment(data, maintype='application', subtype='octet-stream', filename=os.path.basename(path))
            except Exception as e:
                print('Attachment error:', e)
    context = ssl.create_default_context()
    with smtplib.SMTP_SSL('smtp.gmail.com', 465, context=context) as server:
        server.login(SMTP_USER, SMTP_PASS)
        server.send_message(msg)

def process_job(job_id, filename, customer_email):
    input_path = os.path.join(UPLOADS_DIR, filename)
    base = os.path.splitext(filename)[0]
    result_txt = os.path.join(UPLOADS_DIR, base + '_result.txt')
    result_pdf = os.path.join(UPLOADS_DIR, base + '_result.pdf')
    try:
        subprocess.run(['python', 'transcribir.py', input_path, result_txt], check=True, timeout=60*20)
    except Exception as e:
        print('Processing error:', e)
    # send email with attachments if exist
    attachments = []
    if os.path.exists(result_txt):
        attachments.append(result_txt)
    if os.path.exists(result_pdf):
        attachments.append(result_pdf)
    body = 'Hola,\n\nTu archivo ha sido procesado.\n'
    send_email_gmail(customer_email, 'Tu transcripción está lista', body, attachments=attachments)

@app.route('/upload', methods=['POST'])
def upload():
    f = request.files.get('file')
    job_id = request.form.get('job_id') or ''
    email = request.form.get('email') or ''
    if not f:
        return jsonify(error='no file'), 400
    safe = f.filename.replace(' ','_')
    fname = (job_id + '_' if job_id else '') + safe
    path = os.path.join(UPLOADS_DIR, fname)
    f.save(path)
    mapfile = os.path.join(UPLOADS_DIR, 'job_map.json')
    if os.path.exists(mapfile):
        with open(mapfile,'r') as mf:
            m = json.load(mf)
    else:
        m = {}
    if job_id:
        m[job_id] = {'filename': fname, 'email': email}
        with open(mapfile,'w') as mf:
            json.dump(m, mf)
    return jsonify(success=True, filename=fname, job_id=job_id)

@app.route('/webhook', methods=['POST'])
def webhook():
    payload = request.data
    sig = request.headers.get('stripe-signature')
    try:
        event = stripe.Webhook.construct_event(payload, sig, os.getenv('STRIPE_WEBHOOK_SECRET'))
    except Exception as e:
        print('Webhook signature error:', e)
        return jsonify(success=False, error=str(e)), 400
    if event['type'] == 'checkout.session.completed':
        session = event['data']['object']
        job_id = session.get('metadata', {}).get('job_id')
        customer_email = session.get('customer_email')
        mapfile = os.path.join(UPLOADS_DIR, 'job_map.json')
        fname = None
        if os.path.exists(mapfile):
            with open(mapfile,'r') as mf:
                m = json.load(mf)
                entry = m.get(job_id)
                if entry:
                    fname = entry.get('filename')
                    if not customer_email:
                        customer_email = entry.get('email')
        if not fname:
            send_email_gmail(customer_email, 'Falta tu archivo', 'Hemos recibido tu pago pero no encontramos tu archivo. Por favor sube el archivo y pon job_id en el nombre.')
            return jsonify(success=True)
        try:
            process_job(job_id, fname, customer_email)
        except Exception as e:
            print('Process job exception:', e)
    return jsonify(success=True)

if __name__ == '__main__':
    app.run(port=5000, debug=True)
