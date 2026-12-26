"""Optional LangChain graph with a LlamaIndex retriever and the same policy gates."""

from typing import Any

from langchain_core.runnables import RunnableLambda
from llama_index.core.retrievers import BaseRetriever
from llama_index.core.schema import NodeWithScore, QueryBundle, TextNode

from praxistrace.rag.generate import Answer, Assistant
from praxistrace.rag.retrieve import Hit, Question


def build_flow(assistant: Assistant) -> Any:
    class FilteredRetriever(BaseRetriever):
        def _retrieve(self, query_bundle: QueryBundle) -> list[NodeWithScore]:
            q = Question.model_validate_json(query_bundle.query_str)
            hits = assistant.search.find(q)
            return [
                NodeWithScore(
                    node=TextNode(
                        id_=h.source.id, text=h.source.text, metadata={"hit": h.model_dump_json()}
                    ),
                    score=h.rank_score,
                )
                for h in hits
            ]

    retriever = FilteredRetriever()

    def fetch(q: Question) -> tuple[Question, list[Hit]]:
        nodes = retriever.retrieve(q.model_dump_json())
        return q, [Hit.model_validate_json(n.node.metadata["hit"]) for n in nodes]

    def render(inputs: tuple[Question, list[Hit]]) -> Answer:
        return assistant.render(*inputs)

    return RunnableLambda(fetch) | RunnableLambda(render)
