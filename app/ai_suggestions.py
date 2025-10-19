import google.generativeai as genai
from sqlalchemy.orm import Session
from app.database import Task, Interaction, User
from config.settings import settings
from typing import List, Optional
import logging
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


class AISuggestionService:
    """Serviço de sugestões usando Google Gemini AI"""
    
    def __init__(self):
        genai.configure(api_key=settings.gemini_api_key)
        self.model = genai.GenerativeModel('gemini-1.5-pro')
        logger.info("Serviço de IA Gemini inicializado")
    
    def generate_task_suggestions(self, db: Session, user_id: int) -> str:
        """
        Gera sugestões de tarefas baseadas no histórico do usuário
        
        Args:
            db: Sessão do banco de dados
            user_id: ID do usuário
            
        Returns:
            str: Mensagem com sugestões formatadas
        """
        try:
            # Coleta dados do usuário
            user_context = self._build_user_context(db, user_id)
            
            if not user_context:
                return "Ainda não tenho dados suficientes para fazer sugestões personalizadas. Continue usando o sistema! 📊"
            
            # Gera prompt para o Gemini
            prompt = self._create_suggestions_prompt(user_context)
            
            # Chama a API do Gemini
            response = self.model.generate_content(prompt)
            
            # Formata a resposta
            suggestions = response.text
            
            return f"🤖 *Sugestões baseadas no seu histórico:*\n\n{suggestions}"
            
        except Exception as e:
            logger.error(f"Erro ao gerar sugestões: {str(e)}")
            return "Desculpe, não consegui gerar sugestões no momento. Tente novamente mais tarde. 😔"
    
    def _build_user_context(self, db: Session, user_id: int) -> Optional[dict]:
        """Constrói contexto do usuário baseado em histórico"""
        
        # Busca tarefas recentes
        recent_tasks = db.query(Task).filter(
            Task.user_id == user_id
        ).order_by(Task.created_at.desc()).limit(50).all()
        
        if not recent_tasks:
            return None
        
        # Busca interações recentes
        recent_interactions = db.query(Interaction).filter(
            Interaction.user_id == user_id
        ).order_by(Interaction.created_at.desc()).limit(30).all()
        
        # Analisa padrões
        categories = {}
        priorities = {"alta": 0, "média": 0, "baixa": 0}
        statuses = {"concluída": 0, "pendente": 0, "em_progresso": 0, "cancelada": 0}
        
        for task in recent_tasks:
            # Categorias
            if task.category:
                categories[task.category] = categories.get(task.category, 0) + 1
            
            # Prioridades
            if task.priority in priorities:
                priorities[task.priority] += 1
            
            # Status
            if task.status in statuses:
                statuses[task.status] += 1
        
        # Identifica horários mais comuns de criação de tarefas
        task_hours = [task.created_at.hour for task in recent_tasks]
        most_common_hour = max(set(task_hours), key=task_hours.count) if task_hours else None
        
        # Taxa de conclusão
        total_tasks = len(recent_tasks)
        completed_tasks = statuses.get("concluída", 0)
        completion_rate = (completed_tasks / total_tasks * 100) if total_tasks > 0 else 0
        
        return {
            "total_tasks": total_tasks,
            "categories": categories,
            "priorities": priorities,
            "statuses": statuses,
            "completion_rate": completion_rate,
            "most_common_hour": most_common_hour,
            "recent_tasks": [
                {
                    "title": task.title,
                    "category": task.category,
                    "priority": task.priority,
                    "status": task.status
                }
                for task in recent_tasks[:10]  # Últimas 10 tarefas
            ]
        }
    
    def _create_suggestions_prompt(self, context: dict) -> str:
        """Cria prompt para o Gemini baseado no contexto do usuário"""
        
        prompt = f"""Você é um assistente inteligente de gerenciamento de tarefas. 
Analise o histórico do usuário e forneça sugestões personalizadas e práticas.

**Dados do Usuário:**
- Total de tarefas criadas: {context['total_tasks']}
- Taxa de conclusão: {context['completion_rate']:.1f}%
- Categorias mais usadas: {', '.join([f"{cat} ({count})" for cat, count in sorted(context['categories'].items(), key=lambda x: x[1], reverse=True)[:3]])}
- Distribuição de prioridades: Alta ({context['priorities']['alta']}), Média ({context['priorities']['média']}), Baixa ({context['priorities']['baixa']})

**Últimas 10 tarefas:**
"""
        
        for i, task in enumerate(context['recent_tasks'], 1):
            prompt += f"\n{i}. {task['title']} - {task['category'] or 'sem categoria'} - {task['status']}"
        
        prompt += """

Com base nestes dados, forneça:
1. 3-5 sugestões de tarefas que o usuário pode ter esquecido ou que fazem sentido baseado no padrão
2. Dicas práticas de produtividade específicas para o perfil do usuário
3. Se a taxa de conclusão for baixa, sugira estratégias de organização

Seja breve, direto e use emojis de forma moderada. Foque em ações práticas.
"""
        
        return prompt
    
    def analyze_task_priority(self, task_title: str, task_description: Optional[str] = None) -> str:
        """
        Analisa uma tarefa e sugere uma prioridade
        
        Args:
            task_title: Título da tarefa
            task_description: Descrição opcional
            
        Returns:
            str: Prioridade sugerida (alta, média, baixa)
        """
        try:
            prompt = f"""Analise a seguinte tarefa e sugira UMA prioridade: alta, média ou baixa.
Responda APENAS com a palavra: alta, média ou baixa.

Tarefa: {task_title}
"""
            if task_description:
                prompt += f"Descrição: {task_description}\n"
            
            prompt += """
Critérios:
- Alta: urgente, com prazo próximo, impacto importante
- Média: importante mas não urgente, pode esperar alguns dias
- Baixa: pode esperar, não é crítica

Responda apenas: alta, média ou baixa"""
            
            response = self.model.generate_content(prompt)
            priority = response.text.strip().lower()
            
            # Valida a resposta
            if priority in ["alta", "média", "baixa"]:
                return priority
            else:
                return "média"  # Padrão
                
        except Exception as e:
            logger.error(f"Erro ao analisar prioridade: {str(e)}")
            return "média"
    
    def categorize_task(self, task_title: str, task_description: Optional[str] = None) -> Optional[str]:
        """
        Sugere uma categoria para a tarefa
        
        Args:
            task_title: Título da tarefa
            task_description: Descrição opcional
            
        Returns:
            str: Categoria sugerida ou None
        """
        try:
            categories = ["trabalho", "pessoal", "estudo", "casa", "compras", "saúde", "financeiro"]
            
            prompt = f"""Analise a seguinte tarefa e sugira UMA categoria mais apropriada.
Responda APENAS com uma das seguintes categorias: {', '.join(categories)} ou "outro".

Tarefa: {task_title}
"""
            if task_description:
                prompt += f"Descrição: {task_description}\n"
            
            prompt += f"\nResponda apenas com uma palavra da lista: {', '.join(categories)}, outro"
            
            response = self.model.generate_content(prompt)
            category = response.text.strip().lower()
            
            # Valida a resposta
            if category in categories:
                return category
            else:
                return None
                
        except Exception as e:
            logger.error(f"Erro ao categorizar tarefa: {str(e)}")
            return None
    
    def get_productivity_insights(self, db: Session, user_id: int) -> str:
        """
        Gera insights de produtividade para o usuário
        
        Args:
            db: Sessão do banco de dados
            user_id: ID do usuário
            
        Returns:
            str: Mensagem com insights
        """
        try:
            context = self._build_user_context(db, user_id)
            
            if not context:
                return "Ainda não tenho dados suficientes para gerar insights. 📊"
            
            prompt = f"""Você é um coach de produtividade. Analise os dados do usuário e forneça insights valiosos.

**Dados:**
- Taxa de conclusão: {context['completion_rate']:.1f}%
- Total de tarefas: {context['total_tasks']}
- Tarefas concluídas: {context['statuses']['concluída']}
- Tarefas pendentes: {context['statuses']['pendente']}
- Categorias principais: {', '.join([f"{cat} ({count})" for cat, count in sorted(context['categories'].items(), key=lambda x: x[1], reverse=True)[:3]])}

Forneça:
1. Uma análise breve do desempenho
2. Um ponto forte identificado
3. Uma área de melhoria específica
4. Uma dica prática para aumentar a produtividade

Seja encorajador, específico e prático. Use 3-4 parágrafos curtos com emojis moderados.
"""
            
            response = self.model.generate_content(prompt)
            
            return f"📊 *Seus Insights de Produtividade:*\n\n{response.text}"
            
        except Exception as e:
            logger.error(f"Erro ao gerar insights: {str(e)}")
            return "Não consegui gerar insights no momento. 😔"
    
    def parse_user_intent(self, message: str) -> str:
        """
        Identifica a intenção do usuário na mensagem
        
        Args:
            message: Mensagem do usuário
            
        Returns:
            str: Intenção identificada
        """
        message_lower = message.lower()
        
        # Padrões simples de intenção (sem IA para economizar chamadas)
        
        # Ajuda
        if any(word in message_lower for word in ["ajuda", "help", "comando", "como", "oi", "olá", "começar"]):
            return "ajuda"
        
        # Listar tarefas (verificar antes de criar)
        if message_lower in ["tarefas", "minhas tarefas", "listar", "ver tarefas", "mostrar tarefas"]:
            return "listar_tarefas"
        
        # Estatísticas
        if any(word in message_lower for word in ["estatística", "estatísticas", "resumo", "status", "progresso"]):
            return "listar_tarefas"  # Mostra lista com stats
        
        # Criar tarefa
        if any(word in message_lower for word in ["criar", "adicionar", "nova", "novo"]) and "tarefa" in message_lower:
            return "criar_tarefa"
        
        # Completar/concluir
        if any(word in message_lower for word in ["concluir", "concluída", "concluído", "finalizar", "completar", "feito", "ok"]):
            return "completar_tarefa"
        
        # Deletar
        if any(word in message_lower for word in ["deletar", "apagar", "remover", "excluir", "cancelar"]):
            return "deletar_tarefa"
        
        # Lembretes
        if any(word in message_lower for word in ["lembrete", "lembrar", "me lembre", "me avise"]):
            return "criar_lembrete"
        
        # IA - Sugestões
        if any(word in message_lower for word in ["sugestão", "sugestões", "sugerir", "dica", "ideia"]):
            return "pedir_sugestoes"
        
        # IA - Insights
        if any(word in message_lower for word in ["insight", "análise", "analisar", "produtividade", "desempenho"]):
            return "pedir_insights"
        
        return "conversa_geral"


# Instância global do serviço
ai_service = AISuggestionService()

