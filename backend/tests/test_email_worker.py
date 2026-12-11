import asyncio
from unittest.mock import Mock
import httpx
from app.email_worker import EmailSettings, deliver_batch

def test_disabled_worker_does_not_touch_network():
    class NoClient:
        def __getattr__(self,_): raise AssertionError('Network must not be used')
    assert asyncio.run(deliver_batch(EmailSettings(_env_file=None),NoClient()))==0

def test_delivered_email_is_marked_using_lease():
    requests=[]
    def handler(request):
        requests.append(request)
        return httpx.Response(200,json=[{'id':'notification','lease':'claim','recipient':'candidate@example.test','title':'Practice'}]) if request.method=='POST' else httpx.Response(204)
    sender=Mock()
    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await deliver_batch(EmailSettings(_env_file=None,email_delivery_enabled=True,smtp_host='mail.example.test',smtp_from='test@example.test',supabase_url='https://db.example.test',supabase_service_role_key='secret'),client,sender)
    assert asyncio.run(run())==1
    sender.assert_called_once()
    assert requests[1].url.params['delivery_lease']=='eq.claim'

def test_failed_email_is_not_marked_delivered():
    requests=[]
    def handler(request):
        requests.append(request)
        return httpx.Response(200,json=[{'id':'notification','lease':'claim','recipient':'candidate@example.test','title':'Practice'}])
    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await deliver_batch(EmailSettings(_env_file=None,email_delivery_enabled=True,smtp_host='mail.example.test',smtp_from='test@example.test',supabase_url='https://db.example.test',supabase_service_role_key='secret'),client,Mock(side_effect=OSError('offline')))
    assert asyncio.run(run())==0
    assert len(requests)==1
