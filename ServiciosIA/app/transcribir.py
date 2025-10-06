# transcribir.py - transcription + summary + PDF (template)
import sys, os, subprocess
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
try:
    import whisper
except Exception:
    whisper = None
try:
    import openai
except Exception:
    openai = None

def convertir_a_wav(archivo):
    if not archivo.lower().endswith('.wav'):
        salida = archivo + '.wav'
        subprocess.run(['ffmpeg','-i',archivo,'-ar','16000','-ac','1',salida,'-y'], check=True)
        return salida
    return archivo

def transcribir_local(wav, model='small'):
    if whisper is None:
        return None
    model = whisper.load_model(model)
    res = model.transcribe(wav)
    return res.get('text','')

def transcribir_openai(wav):
    if openai is None:
        return None
    openai.api_key = os.getenv('OPENAI_API_KEY')
    with open(wav,'rb') as f:
        res = openai.Audio.transcriptions.create(model='whisper-1', file=f, response_format='text')
    return res

def generar_resumen(texto):
    if openai is None:
        return ''
    openai.api_key = os.getenv('OPENAI_API_KEY')
    resp = openai.Chat.completions.create(model='gpt-4o-mini', messages=[
        {'role':'system','content':'Resume el texto en maximo 5 frases.'},
        {'role':'user','content':texto}
    ], max_tokens=200)
    return resp.choices[0].message.content.strip()

def guardar_txt(path, texto, resumen):
    with open(path,'w',encoding='utf-8') as f:
        f.write('=== TRANSCRIPCION ===\\n\\n')
        f.write(texto + '\\n\\n')
        f.write('=== RESUMEN ===\\n\\n')
        f.write(resumen + '\\n')

def guardar_pdf(path, texto, resumen):
    c = canvas.Canvas(path, pagesize=A4)
    c.setFont('Helvetica',11)
    ancho, alto = A4
    y = alto - 40
    lines = ['=== TRANSCRIPCION ===',''] + texto.splitlines() + ['','=== RESUMEN ===',''] + resumen.splitlines()
    for line in lines:
        if y < 60:
            c.showPage(); c.setFont('Helvetica',11); y = alto - 40
        c.drawString(40,y,line[:110]); y -= 14
    c.save()

if __name__ == '__main__':
    if len(sys.argv) < 2:
        print('Usage: python transcribir.py input_audio [output_txt]')
        sys.exit(1)
    entrada = sys.argv[1]
    salida_txt = sys.argv[2] if len(sys.argv)>2 else os.path.splitext(entrada)[0] + '_result.txt'
    salida_pdf = os.path.splitext(salida_txt)[0] + '.pdf'
    wav = convertir_a_wav(entrada)
    texto = transcribir_local(wav) or transcribir_openai(wav) or '[ERROR] No transcripción'
    resumen = generar_resumen(texto) if texto else ''
    guardar_txt(salida_txt, texto, resumen)
    guardar_pdf(salida_pdf, texto, resumen)
    print('Saved:', salida_txt, salida_pdf)
