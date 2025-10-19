from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.date import DateTrigger
from apscheduler.triggers.cron import CronTrigger
from sqlalchemy.orm import Session
from app.database import Reminder, SessionLocal
from app.whatsapp import whatsapp_service
from datetime import datetime, timedelta
from typing import Optional
import re
import logging

logger = logging.getLogger(__name__)


class ReminderScheduler:
    """Gerenciador de lembretes com agendamento"""
    
    def __init__(self):
        self.scheduler = BackgroundScheduler()
        self.scheduler.start()
        logger.info("Scheduler de lembretes iniciado")
    
    def create_reminder(
        self,
        db: Session,
        user_id: int,
        message: str,
        scheduled_time: datetime,
        task_id: Optional[int] = None,
        recurring: bool = False,
        recurrence_pattern: Optional[str] = None
    ) -> Reminder:
        """Cria um novo lembrete e agenda sua execução"""
        
        reminder = Reminder(
            user_id=user_id,
            task_id=task_id,
            message=message,
            scheduled_time=scheduled_time,
            recurring=recurring,
            recurrence_pattern=recurrence_pattern
        )
        
        db.add(reminder)
        db.commit()
        db.refresh(reminder)
        
        # Agenda o lembrete
        self._schedule_reminder(reminder)
        
        logger.info(f"Lembrete {reminder.id} criado e agendado para {scheduled_time}")
        return reminder
    
    def _schedule_reminder(self, reminder: Reminder):
        """Agenda a execução de um lembrete"""
        
        if reminder.recurring and reminder.recurrence_pattern:
            # Lembrete recorrente
            trigger = self._create_cron_trigger(reminder.recurrence_pattern, reminder.scheduled_time)
        else:
            # Lembrete único
            trigger = DateTrigger(run_date=reminder.scheduled_time)
        
        self.scheduler.add_job(
            func=self._send_reminder,
            trigger=trigger,
            args=[reminder.id],
            id=f"reminder_{reminder.id}",
            replace_existing=True
        )
    
    def _create_cron_trigger(self, pattern: str, base_time: datetime) -> CronTrigger:
        """Cria um trigger cron baseado no padrão de recorrência"""
        
        hour = base_time.hour
        minute = base_time.minute
        
        if pattern == "daily":
            return CronTrigger(hour=hour, minute=minute)
        elif pattern == "weekly":
            day_of_week = base_time.weekday()
            return CronTrigger(day_of_week=day_of_week, hour=hour, minute=minute)
        elif pattern == "monthly":
            day = base_time.day
            return CronTrigger(day=day, hour=hour, minute=minute)
        else:
            # Padrão: diário
            return CronTrigger(hour=hour, minute=minute)
    
    def _send_reminder(self, reminder_id: int):
        """Envia um lembrete via WhatsApp"""
        
        db = SessionLocal()
        
        try:
            reminder = db.query(Reminder).filter(Reminder.id == reminder_id).first()
            
            if not reminder:
                logger.warning(f"Lembrete {reminder_id} não encontrado")
                return
            
            # Obtém o número do usuário
            from app.database import User
            user = db.query(User).filter(User.id == reminder.user_id).first()
            
            if not user:
                logger.warning(f"Usuário {reminder.user_id} não encontrado")
                return
            
            # Formata e envia a mensagem
            message = f"🔔 *LEMBRETE*\n\n{reminder.message}"
            
            if reminder.task_id:
                from app.database import Task
                task = db.query(Task).filter(Task.id == reminder.task_id).first()
                if task:
                    message += f"\n\n📋 Tarefa relacionada: *{task.title}*"
            
            success = whatsapp_service.send_message(user.phone_number, message)
            
            if success:
                reminder.sent = True
                reminder.sent_at = datetime.utcnow()
                
                # Se não é recorrente, remove do scheduler
                if not reminder.recurring:
                    self.cancel_reminder(reminder_id)
                
                db.commit()
                logger.info(f"Lembrete {reminder_id} enviado com sucesso")
            else:
                logger.error(f"Falha ao enviar lembrete {reminder_id}")
                
        except Exception as e:
            logger.error(f"Erro ao processar lembrete {reminder_id}: {str(e)}")
        finally:
            db.close()
    
    def cancel_reminder(self, reminder_id: int):
        """Cancela um lembrete agendado"""
        try:
            self.scheduler.remove_job(f"reminder_{reminder_id}")
            logger.info(f"Lembrete {reminder_id} cancelado")
        except Exception as e:
            logger.warning(f"Erro ao cancelar lembrete {reminder_id}: {str(e)}")
    
    def get_user_reminders(self, db: Session, user_id: int, include_sent: bool = False):
        """Obtém lembretes de um usuário"""
        query = db.query(Reminder).filter(Reminder.user_id == user_id)
        
        if not include_sent:
            query = query.filter(Reminder.sent == False)
        
        return query.order_by(Reminder.scheduled_time).all()
    
    def parse_reminder_from_message(self, message: str) -> Optional[dict]:
        """
        Extrai informações de lembrete de uma mensagem
        
        Exemplos:
        - "lembrete amanhã 14h reunião com cliente"
        - "me lembre daqui 2 horas de ligar para João"
        - "criar lembrete diário 9h tomar remédio"
        """
        result = {
            "message": None,
            "scheduled_time": None,
            "recurring": False,
            "recurrence_pattern": None
        }
        
        # Remove palavras-chave iniciais
        message = re.sub(
            r'^(criar|adicionar|novo)?\s*(lembrete|me lembre|lembrar)\s+',
            '',
            message,
            flags=re.IGNORECASE
        ).strip()
        
        # Detecta recorrência
        recurrence_patterns = {
            "daily": r'\b(diário|diária|todo dia|todos os dias)\b',
            "weekly": r'\b(semanal|toda semana|todas as semanas)\b',
            "monthly": r'\b(mensal|todo mês|todos os meses)\b'
        }
        
        for pattern_name, pattern_regex in recurrence_patterns.items():
            if re.search(pattern_regex, message, re.IGNORECASE):
                result["recurring"] = True
                result["recurrence_pattern"] = pattern_name
                message = re.sub(pattern_regex, '', message, flags=re.IGNORECASE).strip()
                break
        
        # Tenta extrair horário e data
        scheduled_time = self._parse_datetime(message)
        
        if scheduled_time:
            result["scheduled_time"] = scheduled_time
            # Remove informações de data/hora da mensagem
            message = self._remove_datetime_info(message)
            result["message"] = message.strip()
            return result
        
        return None
    
    def _parse_datetime(self, text: str) -> Optional[datetime]:
        """Extrai data e hora de um texto"""
        now = datetime.now()
        
        # Padrões de tempo relativo
        # "daqui X horas"
        match = re.search(r'daqui\s+(\d+)\s+(hora|horas)', text, re.IGNORECASE)
        if match:
            hours = int(match.group(1))
            return now + timedelta(hours=hours)
        
        # "daqui X minutos"
        match = re.search(r'daqui\s+(\d+)\s+(minuto|minutos)', text, re.IGNORECASE)
        if match:
            minutes = int(match.group(1))
            return now + timedelta(minutes=minutes)
        
        # "amanhã"
        if re.search(r'\bamanhã\b', text, re.IGNORECASE):
            tomorrow = now + timedelta(days=1)
            # Tenta extrair hora
            hour_match = re.search(r'(\d{1,2})[h:](\d{2})?', text)
            if hour_match:
                hour = int(hour_match.group(1))
                minute = int(hour_match.group(2)) if hour_match.group(2) else 0
                return tomorrow.replace(hour=hour, minute=minute, second=0, microsecond=0)
            else:
                return tomorrow.replace(hour=9, minute=0, second=0, microsecond=0)
        
        # "hoje" ou hora específica
        hour_match = re.search(r'(\d{1,2})[h:](\d{2})?', text)
        if hour_match:
            hour = int(hour_match.group(1))
            minute = int(hour_match.group(2)) if hour_match.group(2) else 0
            scheduled = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
            
            # Se o horário já passou hoje, agenda para amanhã
            if scheduled <= now:
                scheduled += timedelta(days=1)
            
            return scheduled
        
        # Formato de data DD/MM
        date_match = re.search(r'(\d{1,2})/(\d{1,2})', text)
        if date_match:
            day = int(date_match.group(1))
            month = int(date_match.group(2))
            year = now.year
            
            # Se a data já passou este ano, usa o próximo ano
            try:
                scheduled = datetime(year, month, day, 9, 0)
                if scheduled < now:
                    scheduled = datetime(year + 1, month, day, 9, 0)
                
                # Tenta extrair hora também
                hour_match = re.search(r'(\d{1,2})[h:](\d{2})?', text)
                if hour_match:
                    hour = int(hour_match.group(1))
                    minute = int(hour_match.group(2)) if hour_match.group(2) else 0
                    scheduled = scheduled.replace(hour=hour, minute=minute)
                
                return scheduled
            except ValueError:
                pass
        
        return None
    
    def _remove_datetime_info(self, text: str) -> str:
        """Remove informações de data/hora do texto"""
        # Remove padrões de tempo
        text = re.sub(r'daqui\s+\d+\s+(hora|horas|minuto|minutos)', '', text, flags=re.IGNORECASE)
        text = re.sub(r'\b(amanhã|hoje)\b', '', text, flags=re.IGNORECASE)
        text = re.sub(r'\d{1,2}[h:]\d{0,2}', '', text)
        text = re.sub(r'\d{1,2}/\d{1,2}', '', text)
        text = re.sub(r'\b(diário|diária|semanal|mensal|todo dia|toda semana|todo mês)\b', '', text, flags=re.IGNORECASE)
        
        return text.strip()
    
    def reload_pending_reminders(self, db: Session):
        """Recarrega lembretes pendentes ao iniciar o sistema"""
        reminders = db.query(Reminder).filter(
            Reminder.sent == False,
            Reminder.scheduled_time > datetime.utcnow()
        ).all()
        
        for reminder in reminders:
            self._schedule_reminder(reminder)
        
        logger.info(f"{len(reminders)} lembretes pendentes recarregados")
    
    def shutdown(self):
        """Desliga o scheduler"""
        self.scheduler.shutdown()
        logger.info("Scheduler de lembretes encerrado")


# Instância global do scheduler
reminder_scheduler = ReminderScheduler()

