"""
Agent Orchestrator
LangGraph-based multi-agent workflow coordination
"""

import asyncio
from typing import Dict, Any, List, Optional, Callable
from datetime import datetime
import uuid
import json

from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage
from langchain_google_vertexai import ChatVertexAI
import structlog

from core.config import AgentConfig
from agents.content_generation import ContentGenerationAgent
from agents.audience_targeting import AudienceTargetingAgent
from agents.analytics import AnalyticsAgent
from agents.compliance_audit import ComplianceAuditAgent
from agents.ai_assistant import AIAssistantAgent
from agents.optimization import OptimizationAgent
from models.workflow_state import WorkflowState, WorkflowStatus
from services.workflow_manager import WorkflowManager

logger = structlog.get_logger()


class AgentOrchestrator:
    """
    LangGraph-based orchestrator for multi-agent marketing workflows
    Manages state, execution flow, and error handling across agents
    """

    def __init__(self):
        self.workflow_manager = WorkflowManager()
        self.agents: Dict[str, Any] = {}
        self.workflows: Dict[str, StateGraph] = {}
        self.checkpointer = MemorySaver()

        # LLM for orchestration decisions
        self.llm = ChatVertexAI(
            model_name="gemini-1.5-pro",
            project=AgentConfig.GCP_PROJECT_ID,
            location=AgentConfig.VERTEX_AI_LOCATION,
            temperature=0.1,
        )

    async def initialize(self):
        """Initialize all agents and workflows"""
        try:
            logger.info("Initializing Agent Orchestrator")

            # Initialize individual agents
            await self._initialize_agents()

            # Build workflow graphs
            await self._build_workflows()

            logger.info("Agent Orchestrator initialized successfully")

        except Exception as e:
            logger.error("Failed to initialize Agent Orchestrator", error=str(e))
            raise

    async def _initialize_agents(self):
        """Initialize all specialized agents"""
        self.agents = {
            "content_generation": ContentGenerationAgent(),
            "audience_targeting": AudienceTargetingAgent(),
            "analytics": AnalyticsAgent(),
            "compliance_audit": ComplianceAuditAgent(),
            "ai_assistant": AIAssistantAgent(),
            "optimization": OptimizationAgent(),
        }

        # Initialize each agent
        for agent_name, agent in self.agents.items():
            await agent.initialize()
            logger.info(f"Initialized {agent_name} agent")

    async def _build_workflows(self):
        """Build LangGraph workflows for different use cases"""
        # Campaign Launch Workflow
        self.workflows["campaign_launch"] = self._build_campaign_launch_workflow()

        # Content Generation and Audit Workflow
        self.workflows["content_audit"] = self._build_content_audit_workflow()

        # Optimization Workflow
        self.workflows["optimization"] = self._build_optimization_workflow()

        # AI Assistant Workflow
        self.workflows["ai_assistant"] = self._build_ai_assistant_workflow()

        logger.info("All workflows built successfully")

    def _build_campaign_launch_workflow(self) -> StateGraph:
        """
        Build the campaign launch workflow with compliance audit loop
        Critical path: Content Generation -> Compliance Audit -> Publishing
        """
        workflow = StateGraph(WorkflowState)

        # Add nodes
        workflow.add_node("content_generation", self._content_generation_node)
        workflow.add_node("compliance_audit", self._compliance_audit_node)
        workflow.add_node("audience_targeting", self._audience_targeting_node)
        workflow.add_node("publish_content", self._publish_content_node)
        workflow.add_node("analytics_setup", self._analytics_setup_node)

        # Define edges with conditional logic
        workflow.add_edge("content_generation", "compliance_audit")
        workflow.add_conditional_edges(
            "compliance_audit",
            self._audit_decision,
            {
                "approved": "audience_targeting",
                "rejected": "content_generation",  # Loop back for regeneration
                "manual_review": END  # Human intervention required
            }
        )
        workflow.add_edge("audience_targeting", "publish_content")
        workflow.add_edge("publish_content", "analytics_setup")
        workflow.add_edge("analytics_setup", END)

        # Set entry point
        workflow.set_entry_point("content_generation")

        return workflow.compile(checkpointer=self.checkpointer)

    def _build_content_audit_workflow(self) -> StateGraph:
        """Build the content generation and compliance audit workflow"""
        workflow = StateGraph(WorkflowState)

        workflow.add_node("generate_content", self._content_generation_node)
        workflow.add_node("audit_content", self._compliance_audit_node)
        workflow.add_node("optimize_content", self._optimize_content_node)

        workflow.add_edge("generate_content", "audit_content")
        workflow.add_conditional_edges(
            "audit_content",
            self._audit_decision,
            {
                "approved": END,
                "rejected": "optimize_content",
                "manual_review": END
            }
        )
        workflow.add_edge("optimize_content", "audit_content")

        workflow.set_entry_point("generate_content")

        return workflow.compile(checkpointer=self.checkpointer)

    def _build_optimization_workflow(self) -> StateGraph:
        """Build the campaign optimization workflow"""
        workflow = StateGraph(WorkflowState)

        workflow.add_node("analyze_performance", self._analytics_node)
        workflow.add_node("generate_recommendations", self._optimization_node)
        workflow.add_node("implement_changes", self._implement_changes_node)

        workflow.add_edge("analyze_performance", "generate_recommendations")
        workflow.add_edge("generate_recommendations", "implement_changes")
        workflow.add_edge("implement_changes", END)

        workflow.set_entry_point("analyze_performance")

        return workflow.compile(checkpointer=self.checkpointer)

    def _build_ai_assistant_workflow(self) -> StateGraph:
        """Build the AI assistant workflow for user queries"""
        workflow = StateGraph(WorkflowState)

        workflow.add_node("understand_query", self._understand_query_node)
        workflow.add_node("gather_context", self._gather_context_node)
        workflow.add_node("generate_response", self._ai_assistant_node)
        workflow.add_node("execute_action", self._execute_action_node)

        workflow.add_edge("understand_query", "gather_context")
        workflow.add_edge("gather_context", "generate_response")
        workflow.add_conditional_edges(
            "generate_response",
            self._action_decision,
            {
                "response_only": END,
                "action_required": "execute_action",
            }
        )
        workflow.add_edge("execute_action", END)

        workflow.set_entry_point("understand_query")

        return workflow.compile(checkpointer=self.checkpointer)

    # Node implementations
    async def _content_generation_node(self, state: WorkflowState) -> WorkflowState:
        """Content generation node"""
        try:
            logger.info("Executing content generation", workflow_id=state.workflow_id)

            agent = self.agents["content_generation"]
            result = await agent.execute(state.input_data, state.context)

            state.agent_results["content_generation"] = result
            state.current_node = "content_generation"
            state.execution_path.append("content_generation")

            if result.get("status") == "success":
                state.generated_content = result.get("content", {})
            else:
                state.errors.append(f"Content generation failed: {result.get('error', 'Unknown error')}")

            return state

        except Exception as e:
            logger.error("Content generation node failed", error=str(e))
            state.errors.append(f"Content generation error: {str(e)}")
            return state

    async def _compliance_audit_node(self, state: WorkflowState) -> WorkflowState:
        """Compliance audit node"""
        try:
            logger.info("Executing compliance audit", workflow_id=state.workflow_id)

            agent = self.agents["compliance_audit"]

            # Prepare audit input with generated content
            audit_input = {
                "content": state.generated_content,
                "brand_guidelines": state.context.get("brand_guidelines", {}),
                **state.input_data
            }

            result = await agent.execute(audit_input, state.context)

            state.agent_results["compliance_audit"] = result
            state.current_node = "compliance_audit"
            state.execution_path.append("compliance_audit")

            if result.get("status") == "success":
                state.audit_results = result.get("audit_results", {})
                state.compliance_score = result.get("compliance_score", 0.0)
            else:
                state.errors.append(f"Compliance audit failed: {result.get('error', 'Unknown error')}")

            return state

        except Exception as e:
            logger.error("Compliance audit node failed", error=str(e))
            state.errors.append(f"Compliance audit error: {str(e)}")
            return state

    async def _audience_targeting_node(self, state: WorkflowState) -> WorkflowState:
        """Audience targeting node"""
        try:
            logger.info("Executing audience targeting", workflow_id=state.workflow_id)

            agent = self.agents["audience_targeting"]
            result = await agent.execute(state.input_data, state.context)

            state.agent_results["audience_targeting"] = result
            state.current_node = "audience_targeting"
            state.execution_path.append("audience_targeting")

            if result.get("status") == "success":
                state.targeting_parameters = result.get("targeting_parameters", {})

            return state

        except Exception as e:
            logger.error("Audience targeting node failed", error=str(e))
            state.errors.append(f"Audience targeting error: {str(e)}")
            return state

    async def _analytics_node(self, state: WorkflowState) -> WorkflowState:
        """Analytics node"""
        try:
            logger.info("Executing analytics", workflow_id=state.workflow_id)

            agent = self.agents["analytics"]
            result = await agent.execute(state.input_data, state.context)

            state.agent_results["analytics"] = result
            state.current_node = "analytics"
            state.execution_path.append("analytics")

            return state

        except Exception as e:
            logger.error("Analytics node failed", error=str(e))
            state.errors.append(f"Analytics error: {str(e)}")
            return state

    async def _ai_assistant_node(self, state: WorkflowState) -> WorkflowState:
        """AI assistant node"""
        try:
            logger.info("Executing AI assistant", workflow_id=state.workflow_id)

            agent = self.agents["ai_assistant"]
            result = await agent.execute(state.input_data, state.context)

            state.agent_results["ai_assistant"] = result
            state.current_node = "ai_assistant"
            state.execution_path.append("ai_assistant")

            if result.get("status") == "success":
                state.assistant_response = result.get("response", "")
                state.suggested_actions = result.get("actions", [])

            return state

        except Exception as e:
            logger.error("AI assistant node failed", error=str(e))
            state.errors.append(f"AI assistant error: {str(e)}")
            return state

    # Decision functions
    async def _audit_decision(self, state: WorkflowState) -> str:
        """Decision function for compliance audit results"""
        if not state.audit_results:
            return "rejected"

        compliance_score = state.compliance_score or 0.0

        if compliance_score >= 0.9:
            return "approved"
        elif compliance_score >= 0.7:
            return "manual_review"
        else:
            return "rejected"

    async def _action_decision(self, state: WorkflowState) -> str:
        """Decision function for AI assistant actions"""
        if state.suggested_actions and len(state.suggested_actions) > 0:
            return "action_required"
        return "response_only"

    # Workflow execution methods
    async def execute_workflow(
        self,
        workflow_name: str,
        input_data: Dict[str, Any],
        context: Optional[Dict[str, Any]] = None,
        user_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Execute a workflow with state management and error handling

        Args:
            workflow_name: Name of the workflow to execute
            input_data: Input data for the workflow
            context: Additional context data
            user_id: User ID for tracking

        Returns:
            Workflow execution results
        """
        try:
            if workflow_name not in self.workflows:
                raise ValueError(f"Unknown workflow: {workflow_name}")

            # Create workflow state
            workflow_id = str(uuid.uuid4())
            state = WorkflowState(
                workflow_id=workflow_id,
                workflow_name=workflow_name,
                input_data=input_data,
                context=context or {},
                user_id=user_id,
                status=WorkflowStatus.RUNNING,
                created_at=datetime.utcnow()
            )

            # Record workflow start
            await self.workflow_manager.create_workflow_run(state)

            logger.info(
                "Starting workflow execution",
                workflow_id=workflow_id,
                workflow_name=workflow_name,
                user_id=user_id
            )

            # Execute workflow
            workflow = self.workflows[workflow_name]
            config = {"configurable": {"thread_id": workflow_id}}

            final_state = await workflow.ainvoke(state, config=config)

            # Update final status
            if final_state.errors:
                final_state.status = WorkflowStatus.FAILED
            else:
                final_state.status = WorkflowStatus.COMPLETED

            final_state.completed_at = datetime.utcnow()

            # Record workflow completion
            await self.workflow_manager.update_workflow_run(final_state)

            logger.info(
                "Workflow execution completed",
                workflow_id=workflow_id,
                status=final_state.status.value,
                errors=len(final_state.errors)
            )

            return {
                "workflow_id": workflow_id,
                "status": final_state.status.value,
                "results": final_state.agent_results,
                "errors": final_state.errors,
                "execution_path": final_state.execution_path,
                "completed_at": final_state.completed_at,
            }

        except Exception as e:
            logger.error(
                "Workflow execution failed",
                workflow_name=workflow_name,
                error=str(e)
            )
            return {
                "workflow_id": workflow_id if 'workflow_id' in locals() else None,
                "status": "failed",
                "error": str(e),
                "results": {},
                "errors": [str(e)],
            }

    async def get_workflow_status(self, workflow_id: str) -> Dict[str, Any]:
        """Get workflow execution status"""
        return await self.workflow_manager.get_workflow_status(workflow_id)

    async def list_active_workflows(self, user_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """List active workflows"""
        return await self.workflow_manager.list_active_workflows(user_id)

    async def cancel_workflow(self, workflow_id: str) -> bool:
        """Cancel a running workflow"""
        return await self.workflow_manager.cancel_workflow(workflow_id)

    async def shutdown(self):
        """Cleanup and shutdown orchestrator"""
        logger.info("Shutting down Agent Orchestrator")

        # Shutdown all agents
        for agent_name, agent in self.agents.items():
            try:
                await agent.shutdown()
                logger.info(f"Shutdown {agent_name} agent")
            except Exception as e:
                logger.error(f"Error shutting down {agent_name}", error=str(e))

    # Placeholder node implementations (to be completed)
    async def _publish_content_node(self, state: WorkflowState) -> WorkflowState:
        """Placeholder for content publishing"""
        state.execution_path.append("publish_content")
        return state

    async def _analytics_setup_node(self, state: WorkflowState) -> WorkflowState:
        """Placeholder for analytics setup"""
        state.execution_path.append("analytics_setup")
        return state

    async def _optimize_content_node(self, state: WorkflowState) -> WorkflowState:
        """Placeholder for content optimization"""
        state.execution_path.append("optimize_content")
        return state

    async def _optimization_node(self, state: WorkflowState) -> WorkflowState:
        """Placeholder for optimization"""
        state.execution_path.append("optimization")
        return state

    async def _implement_changes_node(self, state: WorkflowState) -> WorkflowState:
        """Placeholder for implementing changes"""
        state.execution_path.append("implement_changes")
        return state

    async def _understand_query_node(self, state: WorkflowState) -> WorkflowState:
        """Placeholder for query understanding"""
        state.execution_path.append("understand_query")
        return state

    async def _gather_context_node(self, state: WorkflowState) -> WorkflowState:
        """Placeholder for context gathering"""
        state.execution_path.append("gather_context")
        return state

    async def _execute_action_node(self, state: WorkflowState) -> WorkflowState:
        """Placeholder for action execution"""
        state.execution_path.append("execute_action")
        return state