from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.date import DateTrigger
from apscheduler.triggers.cron import CronTrigger
from sqlalchemy import and_, or_
from sqlalchemy.orm import Session
from app.database import Reminder, SessionLocal, Task, User
from app.whatsapp import whatsapp_service
from datetime import datetime, timedelta
from typing import List, Optional
import re
import logging

logger = logging.getLogger(__name__)

# Horário no formato 14h, 14h30 ou 14:30
TIME_PATTERN = re.compile(r'(\d{1,2})[h:](\d{2})?')
DATE_PATTERN = re.compile(r'(\d{1,2})/(\d{1,2})')
RELATIVE_PATTERN = re.compile(r'daqui\s+(\d+)\s+(horas?|minutos?)\b', re.IGNORECASE)
TOMORROW_PATTERN = re.compile(r'\bamanhã\b', re.IGNORECASE)

# Horário usado quando a mensagem traz o dia mas não a hora
DEFAULT_HOUR = 9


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

        self._schedule_reminder(reminder)

        logger.info(f"Lembrete {reminder.id} criado e agendado para {scheduled_time}")
        return reminder

    def _schedule_reminder(self, reminder: Reminder) -> None:
        """Agenda a execução de um lembrete"""

        if reminder.recurring and reminder.recurrence_pattern:
            trigger = self._create_cron_trigger(reminder.recurrence_pattern, reminder.scheduled_time)
        else:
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

        if pattern == "weekly":
            return CronTrigger(day_of_week=base_time.weekday(), hour=hour, minute=minute)
        if pattern == "monthly":
            return CronTrigger(day=base_time.day, hour=hour, minute=minute)
        # "daily" e qualquer padrão desconhecido viram lembrete diário
        return CronTrigger(hour=hour, minute=minute)

    def _send_reminder(self, reminder_id: int) -> None:
        """Envia um lembrete via WhatsApp"""

        db = SessionLocal()

        try:
            reminder = db.query(Reminder).filter(Reminder.id == reminder_id).first()

            if not reminder:
                logger.warning(f"Lembrete {reminder_id} não encontrado")
                return

            user = db.query(User).filter(User.id == reminder.user_id).first()

            if not user:
                logger.warning(f"Usuário {reminder.user_id} não encontrado")
                return

            message = f"🔔 *LEMBRETE*\n\n{reminder.message}"

            if reminder.task_id:
                task = db.query(Task).filter(Task.id == reminder.task_id).first()
                if task:
                    message += f"\n\n📋 Tarefa relacionada: *{task.title}*"

            if whatsapp_service.send_message(user.phone_number, message):
                # Lembretes únicos saem do scheduler sozinhos depois de disparar
                reminder.sent = True
                reminder.sent_at = datetime.utcnow()
                db.commit()
                logger.info(f"Lembrete {reminder_id} enviado com sucesso")
            else:
                logger.error(f"Falha ao enviar lembrete {reminder_id}")

        except Exception:
            logger.exception(f"Erro ao processar lembrete {reminder_id}")
        finally:
            db.close()

    def cancel_reminder(self, reminder_id: int) -> None:
        """Cancela um lembrete agendado"""
        try:
            self.scheduler.remove_job(f"reminder_{reminder_id}")
            logger.info(f"Lembrete {reminder_id} cancelado")
        except Exception as e:
            logger.warning(f"Erro ao cancelar lembrete {reminder_id}: {e}")

    def get_user_reminders(self, db: Session, user_id: int, include_sent: bool = False) -> List[Reminder]:
        """Obtém lembretes de um usuário"""
        query = db.query(Reminder).filter(Reminder.user_id == user_id)

        if not include_sent:
            query = query.filter(Reminder.sent.is_(False))

        return query.order_by(Reminder.scheduled_time).all()

    def parse_reminder_from_message(self, message: str) -> Optional[dict]:
        """
        Extrai informações de lembrete de uma mensagem

        Exemplos:
        - "lembrete amanhã 14h reunião com cliente"
        - "me lembre daqui 2 horas de ligar para João"
        - "criar lembrete diário 9h tomar remédio"
        - "lembrete 25/12 15h festa de natal"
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

        scheduled_time = self._parse_datetime(message)

        if not scheduled_time:
            return None

        result["scheduled_time"] = scheduled_time
        result["message"] = self._remove_datetime_info(message)
        return result

    def _parse_datetime(self, text: str) -> Optional[datetime]:
        """Extrai data e hora de um texto. Devolve None se não houver data ou se ela for inválida."""
        now = datetime.now()

        # "daqui X horas" ou "daqui X minutos"
        relative = RELATIVE_PATTERN.search(text)
        if relative:
            amount = int(relative.group(1))
            if relative.group(2).lower().startswith("hora"):
                return now + timedelta(hours=amount)
            return now + timedelta(minutes=amount)

        time_match = TIME_PATTERN.search(text)
        hour, minute = DEFAULT_HOUR, 0
        if time_match:
            hour = int(time_match.group(1))
            minute = int(time_match.group(2) or 0)
            if hour > 23 or minute > 59:
                return None

        # "amanhã", com ou sem hora
        if TOMORROW_PATTERN.search(text):
            tomorrow = now + timedelta(days=1)
            return tomorrow.replace(hour=hour, minute=minute, second=0, microsecond=0)

        # Data DD/MM, com ou sem hora. Vem antes da hora sozinha para a data não ser ignorada.
        date_match = DATE_PATTERN.search(text)
        if date_match:
            day = int(date_match.group(1))
            month = int(date_match.group(2))
            try:
                scheduled = datetime(now.year, month, day, hour, minute)
                # Se a data já passou este ano, usa o próximo ano
                if scheduled < now:
                    scheduled = scheduled.replace(year=now.year + 1)
            except ValueError:
                return None
            return scheduled

        # Só a hora: hoje, ou amanhã se o horário já passou
        if time_match:
            scheduled = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
            if scheduled <= now:
                scheduled += timedelta(days=1)
            return scheduled

        return None

    def _remove_datetime_info(self, text: str) -> str:
        """Remove informações de data/hora do texto, deixando só a mensagem"""
        text = RELATIVE_PATTERN.sub('', text)
        text = re.sub(r'\b(amanhã|hoje|às)\b', '', text, flags=re.IGNORECASE)
        text = re.sub(r'\d{1,2}[h:]\d{0,2}', '', text)
        text = DATE_PATTERN.sub('', text)
        text = re.sub(r'\s+', ' ', text).strip()
        # "me lembre daqui 2 horas de ligar para João" vira "ligar para João"
        return re.sub(r'^de\s+', '', text, flags=re.IGNORECASE)

    def reload_pending_reminders(self, db: Session) -> None:
        """Recarrega lembretes pendentes e recorrentes ao iniciar o sistema"""
        # scheduled_time é gravado no horário local, então a comparação usa datetime.now()
        reminders = db.query(Reminder).filter(
            or_(
                and_(Reminder.recurring.is_(True), Reminder.recurrence_pattern.isnot(None)),
                and_(Reminder.sent.is_(False), Reminder.scheduled_time > datetime.now())
            )
        ).all()

        for reminder in reminders:
            self._schedule_reminder(reminder)

        logger.info(f"{len(reminders)} lembretes pendentes recarregados")

    def shutdown(self) -> None:
        """Desliga o scheduler"""
        if self.scheduler.running:
            self.scheduler.shutdown()
            logger.info("Scheduler de lembretes encerrado")


# Instância global do scheduler
reminder_scheduler = ReminderScheduler()
