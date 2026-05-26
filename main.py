import os
import asyncio
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
import img2pdf
from pypdf import PdfReader
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

# --- Web Server for Render Health Checks ---
class HealthCheckHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-type", "text/plain")
        self.end_headers()
        self.wfile.write(b"Converter Bot is active!")

    def do_HEAD(self):
        self.send_response(200)
        self.send_header("Content-type", "text/plain")
        self.end_headers()

def run_health_server():
    port = int(os.environ.get("PORT", 10000))
    server = HTTPServer(("0.0.0.0", port), HealthCheckHandler)
    print(f"Health check server running on port {port}")
    server.serve_forever()

# --- Core Bot Logics ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Hi! I am your PDF Converter Bot. 📂\n\n"
        "• Send me an **Image (JPG/PNG)** -> I'll convert it into a PDF.\n"
        "• Send me a **PDF Document** -> I'll read it and tell you its details!"
    )

async def handle_image_to_pdf(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Converts incoming photos into a compiled PDF"""
    await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="upload_document")
    
    # Grab the highest quality photo version sent
    photo_file = await update.message.photo[-1].get_file()
    input_img = f"image_{update.message.message_id}.jpg"
    output_pdf = f"converted_{update.message.message_id}.pdf"
    
    try:
        await photo_file.download_to_drive(input_img)
        
        # Convert image bytes directly to PDF structure
        with open(output_pdf, "wb") as f:
            f.write(img2pdf.convert(input_img))
            
        # Send PDF document back
        with open(output_pdf, "rb") as pdf_out:
            await update.message.reply_document(
                document=pdf_out, 
                filename="Converted_Image.pdf",
                caption="Here is your converted PDF file! 📄"
            )
    except Exception as e:
        print(f"Image conversion error: {e}")
        await update.message.reply_text("Failed to convert this image to PDF.")
    finally:
        # File removal cleanups
        for file in (input_img, output_pdf):
            if os.path.exists(file):
                os.remove(file)

async def handle_pdf_processing(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Validates incoming documents and returns PDF metadata analysis"""
    doc = update.message.document
    if not doc.file_name.lower().endswith('.pdf'):
        await update.message.reply_text("Please send me a file ending with `.pdf` or an image format.")
        return

    await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")
    pdf_path = f"input_{update.message.message_id}.pdf"
    
    try:
        pdf_file = await doc.get_file()
        await pdf_path.download_to_drive(pdf_path)
        
        # Read the PDF structural info using pypdf
        reader = PdfReader(pdf_path)
        pages_count = len(reader.pages)
        
        await update.message.reply_text(
            f"✅ **PDF Received successfully!**\n\n"
            f"📄 **File Name:** `{doc.file_name}`\n"
            f"🔢 **Total Pages:** {pages_count}\n"
            f"⚖️ **File Size:** {round(doc.file_size / 1024, 2)} KB"
        )
    except Exception as e:
        print(f"PDF handling error: {e}")
        await update.message.reply_text("Couldn't process this PDF file.")
    finally:
        if os.path.exists(pdf_path):
            os.remove(pdf_path)

async def main():
    TOKEN = os.environ.get("TELEGRAM_TOKEN")
    if not TOKEN:
        raise ValueError("Missing TELEGRAM_TOKEN variable environment set.")

    # Start dummy health server for Render loop
    threading.Thread(target=run_health_server, daemon=True).start()

    app = Application.builder().token(TOKEN).build()
    
    app.add_handler(CommandHandler("start", start))
    # Intercepts direct photo structural uploads
    app.add_handler(MessageHandler(filters.PHOTO, handle_image_to_pdf))
    # Intercepts raw uncompressed document files
    app.add_handler(MessageHandler(filters.Document.ALL, handle_pdf_processing))
    
    print("PDF Converter engine polling started...")
    
    async with app:
        await app.initialize()
        await app.start()
        await app.updater.start_polling()
        while True:
            await asyncio.sleep(3600)

if __name__ == "__main__":
    asyncio.run(main())
