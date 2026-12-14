from datetime import datetime
from typing import Any, Dict
from pennyutils.domain.handlers.transactions_handler import get_monthly_summary
from pennyutils.core.dtos.transaction_dto import MonthlySummaryDTO

def run(aws_payload: Dict[str, Any], id_user: int) -> Dict[str, Any]:
    """Totals of the period for the authenticated user."""
    # the event is never logged: it carries the token
    print(f'{datetime.now()} Starting AWS lambda function')
    try:
        parameters = aws_payload.get("queryStringParameters") or {}
        # month and year are optional: when both are missing the current month is used
        month = parameters.get('month') or None
        year = parameters.get('year') or None
        # period=all sums the full history (month and year must be omitted)
        period = parameters.get('period') or None

        payload = MonthlySummaryDTO(id_user=id_user, month=month, year=year, period=period,
                                    # only one card; an empty value is refused by the handler, not ignored
                                    id_user_bank_account=parameters.get('id_user_bank_account'),
                                    type=parameters.get('type'),
                                    id_expense_category=parameters.get('id_expense_category'),
                                    id_expense_subcategory=parameters.get('id_expense_subcategory'))

        return get_monthly_summary(payload)
    except ValueError as e:
        # invalid month/year: keep the validation message readable for the frontend
        print(f'Request Failed: Response {e}')
        raise
    except Exception as e:
        print(f'Request Failed: Response {e}')
        raise ValueError(f"Ocorreu um erro inesperado: {e}")
