import json,unittest
from runtime_fixtures import config,bundle,proposal_output
from NCEMS.generation import plan
from NCEMS.batch import build_payload,normalize_result
class TransportTests(unittest.TestCase):
 def test_payloads_and_output_blocks(self):
  jobs=plan(config(),bundle(1,[2]))['jobs']
  for model in config()['models']:
   req=next(x['request'] for x in jobs if x['model']==model and x['condition']=='G-independent');wire=build_payload(req,'attempt_1')
   if model.startswith('gpt'):self.assertEqual(wire['url'],'/v1/responses');self.assertEqual(wire['body']['reasoning']['effort'],'medium')
   elif model.startswith('claude'):self.assertEqual(wire['params']['output_config']['effort'],'medium')
   else:self.assertEqual(wire['metadata']['key'],'attempt_1')
  row={'custom_id':'key','response':{'status_code':200,'body':{'model':'gpt-5.6-sol','status':'completed','output':[{'type':'message','content':[{'type':'output_text','text':'one'},{'type':'output_text','text':'two'}]}]}}}
  key,result=normalize_result('openai',row);self.assertEqual(key,'key');self.assertEqual(result['raw_response'],'one\ntwo')
 def test_google_file_and_claude_success(self):
  key,result=normalize_result('google',{'key':'google-key','response':{'modelVersion':'gemini-4-carbon','candidates':[{'finishReason':'STOP','content':{'parts':[{'text':'visible'},{'text':'hidden','thought':True}]}}],'usageMetadata':{'promptTokenCount':2,'candidatesTokenCount':3,'thoughtsTokenCount':4,'totalTokenCount':9}}})
  self.assertEqual(key,'google-key');self.assertEqual(result['raw_response'],'visible');self.assertEqual(result['usage']['output_tokens'],7)
  key,result=normalize_result('anthropic',{'custom_id':'claude-key','result':{'type':'succeeded','message':{'id':'id','model':'claude-opus-5-5','stop_reason':'end_turn','content':[{'type':'thinking','thinking':'hidden'},{'type':'text','text':'visible'}],'usage':{'input_tokens':2,'output_tokens':3}}}})
  self.assertEqual(key,'claude-key');self.assertEqual(result['raw_response'],'visible');self.assertEqual(result['finish_reason'],'end_turn')
 def test_partial_provider_error(self):
  key,result=normalize_result('anthropic',{'custom_id':'expired','result':{'type':'expired'}})
  self.assertEqual(key,'expired');self.assertIn('error',result)
if __name__=='__main__':unittest.main()
