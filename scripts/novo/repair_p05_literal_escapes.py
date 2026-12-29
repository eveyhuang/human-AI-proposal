"""Preserve literal backslashes that are invalid JSON escapes in saved P05 text."""
import json
import complete_recovered_p05 as batch
from NOVO.measurement_acceptance import accept_response
from NOVO.artifacts import atomic_json,read_json,file_digest


def escape_invalid_backslashes(raw):
    out=[];changes=[];inside=False;i=0
    while i<len(raw):
        c=raw[i]
        if c=='"':inside=not inside;out.append(c);i+=1;continue
        if inside and c=='\\':
            nextc=raw[i+1:i+2]
            valid=bool(nextc) and nextc in '"\\/bfnrt'
            if nextc=='u':
                digits=raw[i+2:i+6];valid=len(digits)==4 and all(d in '0123456789abcdefABCDEF' for d in digits)
            if valid:
                out.extend(raw[i:i+2]);i+=2;continue
            changes.append({'position':i,'before':'\\','after':'\\\\'})
            out.append('\\\\');i+=1;continue
        out.append(c);i+=1
    return ''.join(out),changes


def run():
    repaired=[];remaining=[]
    for entry in read_json(batch.OUT/'launch_manifest.json')['runs']:
        store=batch.open_run(entry['run_dir'])
        try:
            for jid,result in store.selected_outputs().items():
                if not result.get('json_repair',{}).get('unresolved_parse_error'):continue
                j=store.get_job(jid);a=store.get_attempt(j['selected_attempt'])
                req=read_json(store.run_dir/a['request_path'],a['request_file_hash']);response=read_json(store.run_dir/a['response_path'],a['response_file_hash'])
                normalized,changes=escape_invalid_backslashes(response['raw_response'])
                if not changes:remaining.append(jid);continue
                fixed=accept_response(req,{**response,'raw_response':normalized})
                if fixed.get('json_repair',{}).get('unresolved_parse_error') or not fixed['representation_availability'].get('component_texts'):
                    remaining.append(jid);continue
                artifact={'job_id':jid,'record_id':j['target_id'],'response_sha256':a['response_file_hash'],
                          'repair':'escape_invalid_literal_backslashes','changes':changes,'new_api_requests':0,'record':fixed}
                atomic_json(batch.OUT/'local_json_repairs'/(jid+'.json'),artifact)
                repaired.append({'job_id':jid,'record_id':j['target_id'],'changes':len(changes),'availability':fixed['representation_availability']})
        finally:store.close()
    atomic_json(batch.OUT/'local_json_repair_status.json',{'repaired':repaired,'unresolved':remaining},overwrite=True)
    return {'repaired':len(repaired),'unresolved':len(remaining)}


if __name__=='__main__':print(json.dumps(run()))
