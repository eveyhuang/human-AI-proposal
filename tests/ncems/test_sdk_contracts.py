"""Opt-in real SDK serialization tests using only in-memory HTTP transports.

Run with the isolated provider environment; no remote endpoints or credentials.
Missing optional SDKs skip, incompatible installed SDKs fail with a clear reason.
"""
import importlib.util,json,os,unittest
from NCEMS.batch import ProviderBatchAdapter,build_payload,sdk_compatibility,validate_wire_contract


def available(module):
 try:return importlib.util.find_spec(module) is not None
 except ModuleNotFoundError:return False


def http_module():
 try:import httpx2 as http
 except ImportError:import httpx as http
 return http


def request(model,setting):
 return {'task':'proposal','model':model,'settings':{'max_output_tokens':32768,setting:'medium'},'max_output_tokens':32768,'prompt':'TEST_ONLY synthetic scientific request'}

@unittest.skipUnless(os.environ.get('NCEMS_TEST_PROVIDER_SDKS')=='1','Set NCEMS_TEST_PROVIDER_SDKS=1 for installed-SDK serialization checks')
class SDKContractTests(unittest.TestCase):
 @unittest.skipUnless(available('openai'),'Optional OpenAI SDK not installed')
 def test_openai_batch_wire_uses_responses_endpoint(self):
  from openai import OpenAI
  http=http_module();seen=[]
  def handler(req):
   seen.append(req)
   if req.url.path.endswith('/files'):
    return http.Response(200,json={'id':'file-test','object':'file','bytes':1,'created_at':1,'filename':'test.jsonl','purpose':'batch','status':'processed'})
   self.assertTrue(req.url.path.endswith('/batches'))
   return http.Response(200,json={'id':'batch-test','object':'batch','endpoint':'/v1/responses','input_file_id':'file-test','completion_window':'24h','status':'validating'})
  client=OpenAI(api_key='TEST_ONLY',base_url='https://test.invalid/v1',http_client=http.Client(transport=http.MockTransport(handler)),max_retries=0)
  try:
   adapter=ProviderBatchAdapter('openai',client)
   result=adapter.submit_batch([build_payload(request('gpt-5.6-sol','reasoning_effort'),'test-key')],{'batch_id':'test-batch','run_id':'TEST_ONLY','model':'gpt-5.6-sol'})
   self.assertEqual(result['id'],'batch-test');body=json.loads(seen[-1].content)
   self.assertEqual(body['endpoint'],'/v1/responses');self.assertEqual(body['completion_window'],'24h')
   self.assertIn(b'"reasoning":{"effort":"medium"}',seen[0].content)
  finally:client.close()
 @unittest.skipUnless(available('google.genai'),'Optional Google SDK not installed')
 def test_google_standard_serializes_json_control_and_reads_model_output(self):
  from google import genai
  from google.genai import types
  from NOVO.provider_adapters.google import generate
  http=http_module();seen=[]
  def handler(req):
   seen.append(json.loads(req.content))
   return http.Response(200,json={'id':'TEST_ONLY','model':'gemini-4-carbon','status':'completed',
    'steps':[{'type':'model_output','content':[{'type':'text','text':'{"test_only":true}'}]}]})
  client=genai.Client(api_key='TEST_ONLY',http_options=types.HttpOptions(base_url='https://test.invalid',httpx_client=http.Client(transport=http.MockTransport(handler)),retry_options=types.HttpRetryOptions(attempts=1)))
  try:
   req=request('gemini-4-carbon','thinking_level');req['response_mime_type']='application/json'
   result=generate(req,client=client)
   self.assertNotIn('response_mime_type',seen[0])
   self.assertEqual(seen[0]['response_format'],{'type':'text','mime_type':'application/json'})
   self.assertEqual(seen[0]['generation_config']['thinking_level'],'medium')
   self.assertEqual(result['raw_response'],'{"test_only":true}')
  finally:client.close()
 @unittest.skipUnless(available('anthropic'),'Optional Anthropic SDK not installed')
 def test_anthropic_batch_wire_preserves_effort(self):
  from anthropic import Anthropic
  http=http_module();seen=[]
  def handler(req):
   seen.append(req)
   return http.Response(200,json={'id':'msgbatch_test','type':'message_batch','processing_status':'in_progress','request_counts':{'processing':1,'succeeded':0,'errored':0,'canceled':0,'expired':0},'created_at':'2026-11-23T00:00:00Z','expires_at':'2026-11-24T00:00:00Z','ended_at':None,'cancel_initiated_at':None,'results_url':None})
  client=Anthropic(api_key='TEST_ONLY',base_url='https://test.invalid',http_client=http.Client(transport=http.MockTransport(handler)),max_retries=0)
  try:
   result=ProviderBatchAdapter('anthropic',client).submit_batch([build_payload(request('claude-opus-5-5','effort'),'test-key')],{'batch_id':'test-batch','run_id':'TEST_ONLY','model':'claude-opus-5-5'})
   self.assertEqual(result['id'],'msgbatch_test');body=json.loads(seen[0].content)
   self.assertEqual(body['requests'][0]['params']['output_config']['effort'],'medium')
   self.assertEqual(body['requests'][0]['custom_id'],'test-key')
  finally:client.close()
 @unittest.skipUnless(available('google.genai'),'Optional Google SDK not installed')
 def test_google_inline_type_and_wire(self):
  from google import genai
  from google.genai import types
  report=sdk_compatibility('google');self.assertTrue(report['compatible'],report['reason'])
  payload=build_payload(request('gemini-4-carbon','thinking_level'),'test-key')
  validate_wire_contract('google',[payload])
  http=http_module();seen=[]
  def handler(req):
   seen.append(req)
   return http.Response(200,json={'name':'batches/test-batch','metadata':{'state':'BATCH_STATE_PENDING','model':'models/gemini-4-carbon','displayName':'TEST_ONLY'}})
  client=genai.Client(api_key='TEST_ONLY',http_options=types.HttpOptions(base_url='https://test.invalid',httpx_client=http.Client(transport=http.MockTransport(handler)),retry_options=types.HttpRetryOptions(attempts=1)))
  try:
   result=ProviderBatchAdapter('google',client).submit_batch([payload],{'batch_id':'test-batch','run_id':'TEST_ONLY','model':'gemini-4-carbon'})
   self.assertEqual(result['name'],'batches/test-batch');body=json.loads(seen[0].content)
   encoded=json.dumps(body)
   self.assertIn('MEDIUM',encoded);self.assertIn('test-key',encoded);self.assertIn('application/json',encoded)
  finally:client.close()
if __name__=='__main__':unittest.main()
