import json
import os
import sys
import types
import unittest
from unittest.mock import MagicMock, patch

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def _stub(name, **attrs):
    module = types.ModuleType(name)
    for key, value in attrs.items():
        setattr(module, key, value)
    sys.modules[name] = module
    return module


class FakeMonthlySummaryDTO:
    def __init__(self, **kwargs):
        self.__dict__.update(kwargs)


# pennyutils abre conexão com o banco no import; os testes usam stubs.
for pkg in ['pennyutils', 'pennyutils.core', 'pennyutils.core.auth', 'pennyutils.core.dtos',
            'pennyutils.domain', 'pennyutils.domain.handlers']:
    _stub(pkg)
_stub('pennyutils.core.auth.validator', get_authenticated_user_id=MagicMock())
_stub('pennyutils.core.dtos.transaction_dto', MonthlySummaryDTO=FakeMonthlySummaryDTO)
_stub('pennyutils.domain.handlers.transactions_handler', get_monthly_summary=MagicMock())

import app  # noqa: E402
from business import get_balance  # noqa: E402

USER = 7
BALANCE = {'balance': 10.0}


def make_event(parameters=None):
    event = {'headers': {'authorization': 'Bearer x'}}
    if parameters is not None:
        event['queryStringParameters'] = parameters
    return event


@patch.object(app, 'get_authenticated_user_id', return_value=USER)
class LambdaTest(unittest.TestCase):
    def call(self, event):
        result = app.lambda_handler(event, None)
        return result['statusCode'], json.loads(result['body'])

    def payload(self, use_case):
        use_case.assert_called_once()
        return vars(use_case.call_args.args[0])

    @patch.object(get_balance, 'get_monthly_summary')
    def test_unauthorized_returns_401(self, use_case, auth):
        auth.return_value = None

        status, body = self.call(make_event({'id_user': '999'}))

        self.assertEqual((status, body['message']), (401, 'Unauthorized'))
        use_case.assert_not_called()

    @patch.object(get_balance, 'get_monthly_summary')
    def test_authentication_failure_returns_400(self, use_case, auth):
        auth.side_effect = RuntimeError('auth lambda unreachable')

        self.assertEqual(self.call(make_event())[0], 400)
        use_case.assert_not_called()

    @patch.object(get_balance, 'get_monthly_summary', return_value=BALANCE)
    def test_ignores_the_id_user_sent_by_the_client(self, use_case, auth):
        status, body = self.call(make_event({'id_user': '999', 'month': '10', 'year': '2026'}))

        self.assertEqual((status, body['response']), (200, BALANCE))
        self.assertEqual(self.payload(use_case), {'id_user': USER, 'month': '10', 'year': '2026', 'period': None,
                                              'id_user_bank_account': None, 'type': None,
                                              'id_expense_category': None, 'id_expense_subcategory': None})

    @patch.object(get_balance, 'get_monthly_summary', return_value=BALANCE)
    def test_works_without_query_string(self, use_case, auth):
        self.assertEqual(self.call(make_event())[0], 200)
        self.assertEqual(self.payload(use_case), {'id_user': USER, 'month': None, 'year': None, 'period': None,
                                              'id_user_bank_account': None, 'type': None,
                                              'id_expense_category': None, 'id_expense_subcategory': None})

    @patch.object(get_balance, 'get_monthly_summary', return_value=BALANCE)
    def test_passes_the_card_filter(self, use_case, auth):
        self.assertEqual(self.call(make_event({'id_user_bank_account': '5'}))[0], 200)
        self.assertEqual(self.payload(use_case)['id_user_bank_account'], '5')

    @patch.object(get_balance, 'get_monthly_summary', return_value=BALANCE)
    def test_passes_the_list_filters(self, use_case, auth):
        filters = {'type': 'credit', 'id_expense_category': '3', 'id_expense_subcategory': '20'}
        self.call(make_event(filters))
        self.assertEqual({name: self.payload(use_case)[name] for name in filters}, filters)

    @patch.object(get_balance, 'get_monthly_summary', side_effect=ValueError('Mês inválido.'))
    def test_validation_error_keeps_the_message(self, use_case, auth):
        status, body = self.call(make_event({'month': '13', 'year': '2026'}))
        self.assertEqual((status, body['message']), (400, 'Mês inválido.'))

    @patch.object(get_balance, 'get_monthly_summary', side_effect=RuntimeError('db down'))
    def test_unexpected_error_returns_400(self, use_case, auth):
        self.assertEqual(self.call(make_event())[0], 400)


if __name__ == '__main__':
    unittest.main()
