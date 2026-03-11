from config.celery import app
from core.llm import LLMError, LLMTimeoutError, get_llm_client


@app.task(bind=True)
def run_llm_execution(self, execution_id: int):
    """
    Execution を1件取得し、LLM で生成して結果を保存する。
    """
    from .models import Execution

    execution = Execution.objects.filter(id=execution_id).first()
    if not execution:
        return {"error": "Execution not found", "id": execution_id}
    if execution.status not in (Execution.Status.PENDING,):
        return {"skipped": "already processed", "id": execution_id}

    execution.status = Execution.Status.RUNNING
    execution.save(update_fields=["status", "updated_at"])

    try:
        client = get_llm_client()
        messages = [{"role": "user", "content": execution.prompt}]
        model = execution.model_used or None
        result = client.generate_chat(messages=messages, model=model)
        execution.result = result
        execution.status = Execution.Status.SUCCESS
        execution.error_message = ""
    except (LLMError, LLMTimeoutError) as e:
        execution.status = Execution.Status.FAILED
        execution.error_message = str(e)
        execution.result = {}
    except Exception as e:
        execution.status = Execution.Status.FAILED
        execution.error_message = str(e)
        execution.result = {}

    execution.save(update_fields=["status", "result", "error_message", "updated_at"])
    return {"execution_id": execution_id, "status": execution.status}
