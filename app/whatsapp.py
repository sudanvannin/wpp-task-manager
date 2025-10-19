from twilio.rest import Client
from config.settings import settings
import logging

logger = logging.getLogger(__name__)


class WhatsAppService:
    """Serviço para integração com WhatsApp via Twilio"""
    
    def __init__(self):
        self.client = Client(
            settings.twilio_account_sid,
            settings.twilio_auth_token
        )
        self.from_number = settings.twilio_whatsapp_number
    
    def send_message(self, to_number: str, message: str) -> bool:
        """
        Envia uma mensagem via WhatsApp
        
        Args:
            to_number: Número de telefone do destinatário (formato: whatsapp:+5511999999999)
            message: Texto da mensagem
            
        Returns:
            bool: True se enviado com sucesso, False caso contrário
        """
        try:
            # Garante que o número está no formato correto
            if not to_number.startswith("whatsapp:"):
                to_number = f"whatsapp:{to_number}"
            
            message_response = self.client.messages.create(
                body=message,
                from_=self.from_number,
                to=to_number
            )
            
            logger.info(f"Mensagem enviada com sucesso. SID: {message_response.sid}")
            return True
            
        except Exception as e:
            logger.error(f"Erro ao enviar mensagem: {str(e)}")
            return False
    
    def parse_incoming_number(self, number: str) -> str:
        """
        Processa o número recebido do webhook
        
        Args:
            number: Número no formato whatsapp:+5511999999999
            
        Returns:
            str: Número limpo (+5511999999999)
        """
        if number.startswith("whatsapp:"):
            return number.replace("whatsapp:", "")
        return number
    
    def format_task_list(self, tasks: list) -> str:
        """
        Formata uma lista de tarefas para exibição no WhatsApp
        
        Args:
            tasks: Lista de objetos Task
            
        Returns:
            str: Mensagem formatada
        """
        if not tasks:
            return "Você não tem tarefas pendentes. 🎉"
        
        message = "*Suas Tarefas:*\n\n"
        
        for idx, task in enumerate(tasks, 1):
            status_icon = {
                "pendente": "⏳",
                "em_progresso": "🔄",
                "concluída": "✅",
                "cancelada": "❌"
            }.get(task.status, "📋")
            
            priority_icon = {
                "baixa": "🔵",
                "média": "🟡",
                "alta": "🔴"
            }.get(task.priority, "⚪")
            
            message += f"{idx}. {status_icon} *{task.title}*\n"
            message += f"   {priority_icon} Prioridade: {task.priority}\n"
            
            if task.description:
                message += f"   📝 {task.description}\n"
            
            if task.category:
                message += f"   🏷️ {task.category}\n"
            
            message += "\n"
        
        return message
    
    def format_reminder_confirmation(self, reminder) -> str:
        """
        Formata mensagem de confirmação de lembrete
        
        Args:
            reminder: Objeto Reminder
            
        Returns:
            str: Mensagem formatada
        """
        message = "✅ *Lembrete criado com sucesso!*\n\n"
        message += f"📅 Data/Hora: {reminder.scheduled_time.strftime('%d/%m/%Y às %H:%M')}\n"
        message += f"💬 Mensagem: {reminder.message}\n"
        
        if reminder.recurring:
            message += f"🔄 Recorrência: {reminder.recurrence_pattern}\n"
        
        return message


# Instância global do serviço
whatsapp_service = WhatsAppService()

