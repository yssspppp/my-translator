
import streamlit as st
import PyPDF2
from googletrans import Translator, LANGUAGES
from fpdf import FPDF
import io
import re
import os

def extract_text_from_pdf(uploaded_file):
    pdf_reader = PyPDF2.PdfReader(uploaded_file)
    text = ""
    for page_num in range(len(pdf_reader.pages)):
        page = pdf_reader.pages[page_num]
        text += page.extract_text()
    return text

def translate_text_with_glossary(text, dest_language, glossary):
    translator = Translator()
    
    # Create placeholders for glossary terms and store their desired translations
    placeholders = {}
    text_with_placeholders = text
    for i, (original_term, desired_translation) in enumerate(glossary.items()):
        placeholder = f"__GLOSSARY_TERM_{i}__"
        placeholders[placeholder] = desired_translation
        # Replace original terms with placeholders in the English text
        text_with_placeholders = re.sub(r'\b' + re.escape(original_term) + r'\b', placeholder, text_with_placeholders, flags=re.IGNORECASE)

    # Translate the text containing placeholders
    # Split into chunks to avoid API limits for long texts
    chunk_size = 3000
    chunks = [text_with_placeholders[i:i+chunk_size] for i in range(0, len(text_with_placeholders), chunk_size)]
    translated_chunks = []

    for chunk in chunks:
        try:
            translated = translator.translate(chunk, dest=dest_language).text
            translated_chunks.append(translated)
        except Exception as e:
            st.error(f"Translation chunk failed: {e}")
            translated_chunks.append(chunk)

    final_translated_text = "".join(translated_chunks)

    # Replace placeholders in the translated text with the desired glossary translations
    for placeholder, desired_translation in placeholders.items():
        final_translated_text = final_translated_text.replace(placeholder, desired_translation)

    return final_translated_text

class eBookPDF(FPDF):
    def __init__(self, font_path=None, language_code='en'):
        super().__init__()
        self.language_code = language_code
        if font_path and os.path.exists(font_path):
            # Register the Unicode font
            self.add_font('UnicodeFont', '', font_path, uni=True)
            self.font_family_name = 'UnicodeFont'
        else:
            self.font_family_name = 'Arial'

    def header(self):
        self.set_font(self.font_family_name, size=10)
        self.cell(0, 10, 'Translated Light Novel', 0, 1, 'C')
        self.ln(5)

    def footer(self):
        self.set_y(-15)
        self.set_font(self.font_family_name, size=8)
        self.cell(0, 10, f'Page {self.page_no()}', 0, 0, 'C')

    def add_content(self, title, text):
        self.add_page()
        self.set_font(self.font_family_name, size=18)
        self.multi_cell(0, 12, title, align='C')
        self.ln(10)
        self.set_font(self.font_family_name, size=12)
        # Handle newlines and multi-cell for e-book style
        # fpdf2's multi_cell handles UTF-8 automatically when uni=True
        self.multi_cell(0, 8, text)

def generate_pdf(text, title, language_code):
    # Determine which font to use based on language
    font_path = None
    if language_code == 'my':
        font_path = 'fonts/NotoSansMyanmar-Regular.ttf'
    elif language_code == 'ja':
        font_path = 'fonts/NotoSansJP-Regular.ttf'
    
    pdf = eBookPDF(font_path=font_path, language_code=language_code)
    pdf.add_content(title, text)
    # Output as binary string
    return pdf.output(dest='S')

st.set_page_config(layout="wide", page_title="Light Novel Translator")
st.title("📖 Light Novel PDF Translator")

# Sidebar for Glossary
st.sidebar.header("Context Glossary")
st.sidebar.info("Format: English:Translation (e.g., 'Elias:အဲလီးယပ်စ်')")
glossary_input = st.sidebar.text_area("Glossary Entries", height=200, value=
"""Elias:အဲလီးယပ်စ်
Sylvie:ဆီလ်ဗီ
Magic:မှော်ပညာ
Spirit:ဝိညာဉ်
""")

glossary = {}
for line in glossary_input.split("\n"):
    if ":" in line:
        key, value = line.split(":", 1)
        glossary[key.strip()] = value.strip()

# Main App Logic
uploaded_file = st.file_uploader("Upload English PDF", type="pdf")

if uploaded_file is not None:
    st.success(f"File '{uploaded_file.name}' uploaded!")
    
    if 'extracted_text' not in st.session_state:
        with st.spinner("Extracting text..."):
            st.session_state.extracted_text = extract_text_from_pdf(uploaded_file)
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("Original Text")
        st.text_area("English", st.session_state.extracted_text, height=400)

    with col2:
        st.subheader("Translation Settings")
        language_options = {name: code for code, name in LANGUAGES.items()}
        preferred_languages = {"Burmese": "my", "Japanese": "ja", "Spanish": "es", "French": "fr"}
        sorted_language_names = list(preferred_languages.keys()) + sorted([l for l in language_options.keys() if l not in preferred_languages])
        
        target_lang_name = st.selectbox("Target Language", sorted_language_names, index=0)
        target_lang_code = language_options[target_lang_name]
        
        if st.button("Translate Now"):
            with st.spinner(f"Translating to {target_lang_name}..."):
                st.session_state.translated_text = translate_text_with_glossary(st.session_state.extracted_text, target_lang_code, glossary)
        
        if 'translated_text' in st.session_state:
            st.text_area(f"Translated ({target_lang_name})", st.session_state.translated_text, height=400)
            
            # Export Options
            st.markdown("### Export Options")
            col_txt, col_pdf = st.columns(2)
            
            with col_txt:
                st.download_button(
                    label="Download TXT",
                    data=st.session_state.translated_text.encode("utf-8"),
                    file_name=f"translated_{uploaded_file.name.replace('.pdf', '')}.txt",
                    mime="text/plain"
                )
            
            with col_pdf:
                try:
                    pdf_output = generate_pdf(st.session_state.translated_text, f"Translated: {uploaded_file.name}", target_lang_code)
                    st.download_button(
                        label="Download PDF (E-book Style)",
                        data=pdf_output,
                        file_name=f"translated_{uploaded_file.name}",
                        mime="application/pdf"
                    )
                except Exception as e:
                    st.error(f"PDF generation failed: {e}. Ensure font files are present in 'fonts/' directory.")

st.sidebar.markdown("---")
st.sidebar.caption("Powered by Streamlit, PyPDF2, Googletrans, and FPDF2.")
