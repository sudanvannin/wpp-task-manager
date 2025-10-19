from sqlalchemy.orm import Session
from app.tasks import TaskManager
from app.reminders import reminder_scheduler
from app.ai_suggestions import ai_service
from app.whatsapp import whatsapp_service
import logging

logger = logging.getLogger(__name__)


class WhatsAppBot:
    """Bot principal que processa mensagens do WhatsApp"""
    
    def __init__(self):
        self.help_message = """🤖 *Task Manager Bot*

📋 *TAREFAS*
• Criar: "comprar pão" ou "criar tarefa estudar"
• Listar: "tarefas" ou "minhas tarefas"
• Concluir: "concluir 1" ou "completar tarefa 2"
• Deletar: "deletar 1" ou "apagar tarefa 2"

⏰ *LEMBRETES*
• "lembrete amanhã 14h reunião"
• "me lembre daqui 2 horas ligar João"
• "lembrete diário 9h tomar vitamina"
• "lembrete 25/12 15h festa"

🤖 *IA (sugestões inteligentes)*
• "sugestões" - ideias baseadas no seu histórico
• "insights" - análise da sua produtividade

📊 *STATUS*
• "estatísticas" ou "resumo" - ver seu progresso

💡 *DICA:* Fale naturalmente! Ex:
"fazer pix para Maria amanhã 14h"
Eu entendo e crio tarefa + lembrete automaticamente!

Use *ajuda* para ver esta mensagem."""
    
    def process_message(self, db: Session, phone_number: str, message: str) -> str:
        """
        Processa uma mensagem recebida e retorna a resposta
        
        Args:
            db: Sessão do banco de dados
            phone_number: Número do WhatsApp do usuário
            message: Mensagem recebida
            
        Returns:
            str: Resposta para o usuário
        """
        try:
            # Inicializa o gerenciador de tarefas
            task_manager = TaskManager(db)
            
            # Obtém ou cria o usuário
            user = task_manager.get_or_create_user(phone_number)
            
            # Identifica a intenção
            intent = ai_service.parse_user_intent(message)
            
            # Salva a interação
            task_manager.save_interaction(user.id, message, intent=intent)
            
            # Processa baseado na intenção
            response = self._handle_intent(db, user.id, task_manager, message, intent)
            
            # Salva a resposta na interação
            task_manager.save_interaction(user.id, message, response=response, intent=intent)
            
            return response
            
        except Exception as e:
            logger.error(f"Erro ao processar mensagem: {str(e)}")
            return "Desculpe, ocorreu um erro ao processar sua mensagem. Tente novamente. 😔"
    
    def _handle_intent(
        self,
        db: Session,
        user_id: int,
        task_manager: TaskManager,
        message: str,
        intent: str
    ) -> str:
        """Processa a mensagem baseado na intenção identificada"""
        
        if intent == "criar_tarefa":
            return self._handle_create_task(task_manager, user_id, message)
        
        elif intent == "listar_tarefas":
            return self._handle_list_tasks(task_manager, user_id, message)
        
        elif intent == "completar_tarefa":
            return self._handle_complete_task(task_manager, user_id, message)
        
        elif intent == "deletar_tarefa":
            return self._handle_delete_task(task_manager, user_id, message)
        
        elif intent == "criar_lembrete":
            return self._handle_create_reminder(db, user_id, message)
        
        elif intent == "pedir_sugestoes":
            return ai_service.generate_task_suggestions(db, user_id)
        
        elif intent == "pedir_insights":
            return ai_service.get_productivity_insights(db, user_id)
        
        elif intent == "ajuda":
            return self.help_message
        
        else:
            # Conversa geral - tenta interpretar como criação de tarefa ou oferece ajuda
            if len(message.split()) > 2:
                return self._handle_create_task(task_manager, user_id, message)
            else:
                return f"Não entendi. {self.help_message}"
    
    def _handle_create_task(self, task_manager: TaskManager, user_id: int, message: str) -> str:
        """Cria uma nova tarefa"""
        
        # Parse da mensagem
        task_info = task_manager.parse_task_from_message(message)
        
        if not task_info["title"]:
            return "❌ Não entendi a tarefa.\n\n💡 Exemplos:\n• comprar leite\n• criar tarefa estudar Python\n• alta trabalho reunião amanhã"
        
        # Usa IA para sugerir categoria se não foi especificada
        if not task_info.get("category"):
            task_info["category"] = ai_service.categorize_task(task_info["title"])
        
        # Cria a tarefa
        task = task_manager.create_task(
            user_id=user_id,
            title=task_info["title"],
            priority=task_info["priority"],
            category=task_info["category"]
        )
        
        # Formata resposta
        priority_emoji = {"alta": "🔴", "média": "🟡", "baixa": "🔵"}.get(task.priority, "⚪")
        
        response = f"✅ *Tarefa #{task.id} criada!*\n\n"
        response += f"📋 {task.title}\n"
        response += f"{priority_emoji} Prioridade: {task.priority}\n"
        
        if task.category:
            response += f"🏷️ {task.category}\n"
        
        response += f"\n💬 Para concluir: *concluir {task.id}*"
        
        return response
    
    def _handle_list_tasks(self, task_manager: TaskManager, user_id: int, message: str) -> str:
        """Lista tarefas do usuário"""
        
        # Verifica se quer filtrar por status
        status = None
        if "pendente" in message.lower():
            status = "pendente"
        elif "concluída" in message.lower() or "completa" in message.lower():
            status = "concluída"
        elif "progresso" in message.lower():
            status = "em_progresso"
        
        # Busca tarefas
        tasks = task_manager.get_user_tasks(user_id, status=status, limit=15)
        
        if not tasks:
            if status:
                return f"📭 Nenhuma tarefa com status '{status}'.\n\n💡 Digite *tarefas* para ver todas."
            else:
                return "📭 *Você ainda não tem tarefas!*\n\n💡 Crie uma agora:\n• comprar pão\n• criar tarefa estudar\n\n Digite *ajuda* para ver todos os comandos."
        
        # Formata lista usando o serviço do WhatsApp
        response = whatsapp_service.format_task_list(tasks)
        
        # Adiciona estatísticas
        stats = task_manager.get_user_stats(user_id)
        response += f"\n📊 *Seu Progresso:*\n"
        response += f"✅ Concluídas: {stats['concluidas']} ({stats['taxa_conclusao']:.0f}%)\n"
        response += f"⏳ Pendentes: {stats['pendentes']}\n"
        response += f"📈 Total: {stats['total']}\n"
        
        if stats['pendentes'] > 0:
            response += f"\n💪 Continue assim! Para concluir: *concluir [número]*"
        else:
            response += f"\n🎉 Parabéns! Todas as tarefas concluídas!"
        
        return response
    
    def _handle_complete_task(self, task_manager: TaskManager, user_id: int, message: str) -> str:
        """Marca uma tarefa como concluída"""
        
        # Tenta extrair ID da tarefa
        import re
        match = re.search(r'\d+', message)
        
        if not match:
            return "Por favor, informe o número da tarefa.\n\nExemplo: 'completar tarefa 1'"
        
        task_id = int(match.group())
        
        # Atualiza a tarefa
        task = task_manager.update_task_status(task_id, user_id, "concluída")
        
        if not task:
            return f"Tarefa #{task_id} não encontrada. Use 'listar tarefas' para ver suas tarefas."
        
        return f"🎉 *Parabéns!*\n\nTarefa concluída: *{task.title}*\n\nContinue assim! 💪"
    
    def _handle_delete_task(self, task_manager: TaskManager, user_id: int, message: str) -> str:
        """Deleta uma tarefa"""
        
        # Tenta extrair ID da tarefa
        import re
        match = re.search(r'\d+', message)
        
        if not match:
            return "Por favor, informe o número da tarefa.\n\nExemplo: 'deletar tarefa 1'"
        
        task_id = int(match.group())
        
        # Busca a tarefa antes de deletar para mostrar confirmação
        task = task_manager.get_task_by_id(task_id, user_id)
        
        if not task:
            return f"Tarefa #{task_id} não encontrada."
        
        task_title = task.title
        
        # Deleta a tarefa
        success = task_manager.delete_task(task_id, user_id)
        
        if success:
            return f"🗑️ Tarefa deletada: *{task_title}*"
        else:
            return "Erro ao deletar a tarefa. Tente novamente."
    
    def _handle_create_reminder(self, db: Session, user_id: int, message: str) -> str:
        """Cria um novo lembrete"""
        
        # Parse da mensagem
        reminder_info = reminder_scheduler.parse_reminder_from_message(message)
        
        if not reminder_info or not reminder_info["scheduled_time"]:
            return """Não consegui entender quando você quer ser lembrado.

*Exemplos:*
• "lembrete amanhã 14h reunião"
• "lembrete daqui 2 horas ligar João"
• "lembrete diário 9h tomar remédio"
• "lembrete 25/12 15h festa"""
        
        if not reminder_info["message"]:
            return "Por favor, inclua uma mensagem para o lembrete."
        
        # Cria o lembrete
        reminder = reminder_scheduler.create_reminder(
            db=db,
            user_id=user_id,
            message=reminder_info["message"],
            scheduled_time=reminder_info["scheduled_time"],
            recurring=reminder_info["recurring"],
            recurrence_pattern=reminder_info["recurrence_pattern"]
        )
        
        # Formata resposta usando o serviço do WhatsApp
        response = whatsapp_service.format_reminder_confirmation(reminder)
        
        return response
    
    def send_welcome_message(self, phone_number: str, name: str = None) -> bool:
        """Envia mensagem de boas-vindas para novos usuários"""
        
        greeting = f"Olá{f' {name}' if name else ''}! 👋\n\n"
        greeting += "Bem-vindo ao *Task Manager Bot*!\n\n"
        greeting += "Eu vou te ajudar a gerenciar suas tarefas e lembretes. "
        greeting += "Posso até dar sugestões inteligentes baseadas no seu histórico! 🤖\n\n"
        greeting += self.help_message
        
        return whatsapp_service.send_message(phone_number, greeting)


# Instância global do bot
whatsapp_bot = WhatsAppBot()

