from sqlalchemy.orm import Session
from app.database import Task, User, Interaction
from datetime import datetime
from typing import List, Optional
import re


class TaskManager:
    """Gerenciador de tarefas"""
    
    def __init__(self, db: Session):
        self.db = db
    
    def create_task(
        self,
        user_id: int,
        title: str,
        description: Optional[str] = None,
        priority: str = "média",
        category: Optional[str] = None
    ) -> Task:
        """Cria uma nova tarefa"""
        task = Task(
            user_id=user_id,
            title=title,
            description=description,
            priority=priority,
            category=category,
            status="pendente"
        )
        
        self.db.add(task)
        self.db.commit()
        self.db.refresh(task)
        
        return task
    
    def get_user_tasks(
        self,
        user_id: int,
        status: Optional[str] = None,
        limit: Optional[int] = None
    ) -> List[Task]:
        """Obtém tarefas de um usuário"""
        query = self.db.query(Task).filter(Task.user_id == user_id)
        
        if status:
            query = query.filter(Task.status == status)
        
        query = query.order_by(Task.created_at.desc())
        
        if limit:
            query = query.limit(limit)
        
        return query.all()
    
    def get_task_by_id(self, task_id: int, user_id: int) -> Optional[Task]:
        """Obtém uma tarefa específica"""
        return self.db.query(Task).filter(
            Task.id == task_id,
            Task.user_id == user_id
        ).first()
    
    def update_task_status(self, task_id: int, user_id: int, status: str) -> Optional[Task]:
        """Atualiza o status de uma tarefa"""
        task = self.get_task_by_id(task_id, user_id)
        
        if task:
            task.status = status
            task.updated_at = datetime.utcnow()
            
            if status == "concluída":
                task.completed_at = datetime.utcnow()
            
            self.db.commit()
            self.db.refresh(task)
        
        return task
    
    def delete_task(self, task_id: int, user_id: int) -> bool:
        """Deleta uma tarefa"""
        task = self.get_task_by_id(task_id, user_id)
        
        if task:
            self.db.delete(task)
            self.db.commit()
            return True
        
        return False
    
    def get_or_create_user(self, phone_number: str, name: Optional[str] = None) -> User:
        """Obtém ou cria um usuário"""
        user = self.db.query(User).filter(User.phone_number == phone_number).first()
        
        if not user:
            user = User(phone_number=phone_number, name=name)
            self.db.add(user)
            self.db.commit()
            self.db.refresh(user)
        
        return user
    
    def save_interaction(
        self,
        user_id: int,
        message: str,
        response: Optional[str] = None,
        intent: Optional[str] = None
    ):
        """Salva uma interação do usuário para análise"""
        interaction = Interaction(
            user_id=user_id,
            message=message,
            response=response,
            intent=intent
        )
        
        self.db.add(interaction)
        self.db.commit()
    
    def parse_task_from_message(self, message: str) -> dict:
        """
        Extrai informações de tarefa de uma mensagem
        
        Exemplos:
        - "criar tarefa comprar leite"
        - "adicionar tarefa alta reunião com cliente"
        - "nova tarefa trabalho finalizar relatório"
        """
        result = {
            "title": None,
            "priority": "média",
            "category": None
        }
        
        # Remove palavras-chave iniciais
        message = re.sub(
            r'^(criar|adicionar|nova)\s+(tarefa|task)\s+',
            '',
            message,
            flags=re.IGNORECASE
        ).strip()
        
        # Detecta prioridade
        priority_patterns = {
            "alta": r'\b(alta|urgente|importante|prioridade alta)\b',
            "baixa": r'\b(baixa|pode esperar|prioridade baixa)\b'
        }
        
        for priority, pattern in priority_patterns.items():
            if re.search(pattern, message, re.IGNORECASE):
                result["priority"] = priority
                message = re.sub(pattern, '', message, flags=re.IGNORECASE).strip()
                break
        
        # Detecta categoria comum
        categories = ["trabalho", "pessoal", "estudo", "casa", "compras", "saúde"]
        for category in categories:
            if re.search(rf'\b{category}\b', message, re.IGNORECASE):
                result["category"] = category
                message = re.sub(rf'\b{category}\b', '', message, flags=re.IGNORECASE).strip()
                break
        
        # O que sobrou é o título
        result["title"] = message.strip()
        
        return result
    
    def get_user_stats(self, user_id: int) -> dict:
        """Obtém estatísticas das tarefas do usuário"""
        tasks = self.db.query(Task).filter(Task.user_id == user_id).all()
        
        total = len(tasks)
        pendentes = len([t for t in tasks if t.status == "pendente"])
        em_progresso = len([t for t in tasks if t.status == "em_progresso"])
        concluidas = len([t for t in tasks if t.status == "concluída"])
        
        return {
            "total": total,
            "pendentes": pendentes,
            "em_progresso": em_progresso,
            "concluidas": concluidas,
            "taxa_conclusao": (concluidas / total * 100) if total > 0 else 0
        }

