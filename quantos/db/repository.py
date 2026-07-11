"""Research repository — persist experiments and memory."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from quantos.db.models import ExperimentRecord, ResearchMemoryRecord
from quantos.models.domain import Experiment, ResearchMemory


class ResearchRepository:
    """Persists experiments and research memory to the database."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save_experiment(self, experiment: Experiment) -> Experiment:
        record = ExperimentRecord(
            id=str(experiment.id),
            strategy_id=str(experiment.strategy_id),
            genome_name=experiment.genome_name,
            hypothesis=experiment.hypothesis,
            status=experiment.status,
            verdict=experiment.verdict,
            lesson=experiment.lesson,
            in_sample_result=(
                experiment.in_sample_result.model_dump(mode="json")
                if experiment.in_sample_result
                else {}
            ),
            out_of_sample_result=(
                experiment.out_of_sample_result.model_dump(mode="json")
                if experiment.out_of_sample_result
                else {}
            ),
            walk_forward_pass_rate=experiment.walk_forward_pass_rate,
            monte_carlo_survival=experiment.monte_carlo_survival,
            edge_assessment=(
                experiment.edge_assessment.model_dump(mode="json")
                if experiment.edge_assessment
                else {}
            ),
            rejection_reasons=experiment.rejection_reasons or [],
            created_at=experiment.created_at,
            completed_at=experiment.completed_at,
        )
        self._session.add(record)
        await self._session.commit()
        return experiment

    async def get_experiment(self, experiment_id: UUID) -> Experiment | None:
        result = await self._session.execute(
            select(ExperimentRecord).where(ExperimentRecord.id == str(experiment_id))
        )
        record = result.scalar_one_or_none()
        if not record:
            return None
        return self._record_to_experiment(record)

    async def list_experiments(self, limit: int = 50) -> list[Experiment]:
        result = await self._session.execute(
            select(ExperimentRecord).order_by(ExperimentRecord.created_at.desc()).limit(limit)
        )
        return [self._record_to_experiment(r) for r in result.scalars()]

    async def save_memory(self, memory: ResearchMemory) -> ResearchMemory:
        record = ResearchMemoryRecord(
            id=str(memory.id),
            strategy_id=str(memory.strategy_id) if memory.strategy_id else None,
            experiment_id=str(memory.experiment_id) if memory.experiment_id else None,
            insight_type=memory.insight_type,
            summary=memory.summary,
            hypothesis=memory.hypothesis,
            outcome=memory.outcome,
            lesson=memory.lesson,
            evidence=memory.evidence,
            embedding_json=memory.embedding,
            metadata_=memory.metadata,
            created_at=memory.created_at,
        )
        self._session.add(record)
        await self._session.commit()

        # Also store in vector memory for semantic search
        if memory.embedding:
            from quantos.db.vector_store import VectorMemoryStore

            vector_store = VectorMemoryStore(self._session)
            await vector_store.store_memory_embedding(memory)

        return memory

    async def list_memory(
        self, outcome: str | None = None, limit: int = 50
    ) -> list[ResearchMemory]:
        query = select(ResearchMemoryRecord).order_by(ResearchMemoryRecord.created_at.desc())
        if outcome:
            query = query.where(ResearchMemoryRecord.outcome == outcome)
        query = query.limit(limit)
        result = await self._session.execute(query)
        return [self._record_to_memory(r) for r in result.scalars()]

    async def search_lessons(self, keyword: str, limit: int = 20) -> list[ResearchMemory]:
        result = await self._session.execute(
            select(ResearchMemoryRecord)
            .where(ResearchMemoryRecord.lesson.ilike(f"%{keyword}%"))
            .order_by(ResearchMemoryRecord.created_at.desc())
            .limit(limit)
        )
        return [self._record_to_memory(r) for r in result.scalars()]

    def _record_to_experiment(self, record: ExperimentRecord) -> Experiment:
        from quantos.models.domain import BacktestResult, EdgeAssessment

        edge = None
        if record.edge_assessment:
            edge = EdgeAssessment.model_validate(record.edge_assessment)

        return Experiment(
            id=UUID(record.id),
            strategy_id=UUID(record.strategy_id),
            genome_name=record.genome_name,
            hypothesis=record.hypothesis,
            status=record.status,
            verdict=record.verdict,
            lesson=record.lesson,
            in_sample_result=(
                BacktestResult.model_validate(record.in_sample_result)
                if record.in_sample_result
                else None
            ),
            out_of_sample_result=(
                BacktestResult.model_validate(record.out_of_sample_result)
                if record.out_of_sample_result
                else None
            ),
            walk_forward_pass_rate=record.walk_forward_pass_rate,
            monte_carlo_survival=record.monte_carlo_survival,
            edge_assessment=edge,
            rejection_reasons=record.rejection_reasons or [],
            created_at=record.created_at,
            completed_at=record.completed_at,
        )

    def _record_to_memory(self, record: ResearchMemoryRecord) -> ResearchMemory:
        return ResearchMemory(
            id=UUID(record.id),
            strategy_id=UUID(record.strategy_id) if record.strategy_id else None,
            experiment_id=UUID(record.experiment_id) if record.experiment_id else None,
            insight_type=record.insight_type,
            summary=record.summary,
            hypothesis=record.hypothesis,
            outcome=record.outcome,
            lesson=record.lesson,
            evidence=record.evidence or [],
            metadata=record.metadata_ or {},
            embedding=record.embedding_json,
            created_at=record.created_at,
        )
