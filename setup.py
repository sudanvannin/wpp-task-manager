"""
Script de configuração inicial do WhatsApp Task Manager
"""
import os
import secrets
from pathlib import Path


def setup_project():
    """Configura o projeto pela primeira vez"""
    
    print("=" * 60)
    print("WhatsApp Task Manager - Setup Inicial")
    print("=" * 60)
    print()
    
    # Verifica se .env já existe
    env_file = Path(".env")
    if env_file.exists():
        response = input(".env já existe. Deseja sobrescrever? (s/N): ")
        if response.lower() != 's':
            print("Setup cancelado.")
            return
    
    print("Vamos configurar suas credenciais...\n")
    
    # Twilio
    print("1. TWILIO (WhatsApp)")
    print("   Obtenha em: https://console.twilio.com/")
    twilio_sid = input("   Account SID: ").strip()
    twilio_token = input("   Auth Token: ").strip()
    twilio_number = input("   WhatsApp Number (ex: whatsapp:+14155238886): ").strip()
    
    print()
    
    # Gemini
    print("2. GOOGLE GEMINI AI")
    print("   Obtenha em: https://makersuite.google.com/app/apikey")
    gemini_key = input("   API Key: ").strip()
    
    print()
    
    # Gera secret key
    secret_key = secrets.token_urlsafe(32)
    
    # Cria arquivo .env
    env_content = f"""# Twilio Configuration
TWILIO_ACCOUNT_SID={twilio_sid}
TWILIO_AUTH_TOKEN={twilio_token}
TWILIO_WHATSAPP_NUMBER={twilio_number}

# Google Gemini API
GEMINI_API_KEY={gemini_key}

# Application Settings
DATABASE_URL=sqlite:///./taskmanager.db
SECRET_KEY={secret_key}
DEBUG=True
"""
    
    env_file.write_text(env_content, encoding='utf-8')
    
    print("✅ Arquivo .env criado com sucesso!")
    print()
    print("=" * 60)
    print("Próximos passos:")
    print("=" * 60)
    print("1. Instale as dependências:")
    print("   pip install -r requirements.txt")
    print()
    print("2. Execute a aplicação:")
    print("   python main.py")
    print()
    print("3. Configure o webhook no Twilio:")
    print("   - Em desenvolvimento, use ngrok: ngrok http 8000")
    print("   - Configure no Twilio: https://sua-url/webhook")
    print()
    print("Documentação completa: README.md")
    print("=" * 60)


if __name__ == "__main__":
    try:
        setup_project()
    except KeyboardInterrupt:
        print("\n\nSetup cancelado pelo usuário.")
    except Exception as e:
        print(f"\n❌ Erro durante setup: {e}")

