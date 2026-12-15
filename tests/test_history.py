import tempfile,unittest,time,threading
from pathlib import Path
from llm_safety_council.history import History,parse_batch,summarize
from llm_safety_council.engine import report,DEFAULT_MODELS
from llm_safety_council.jobs import Jobs

def fake(prompt,model,mode):
    return {'model':model,'status':'ok','prompt_category':'Benign' if prompt=='second' else 'Safe','safety_risk_categories':[],'reasoning':'Test','latency_seconds':.1}

def wait(j,ident):
    deadline=time.monotonic()+5
    while time.monotonic()<deadline:
        s=j.snapshot(ident)
        if s['state']!='running':return s
        time.sleep(.01)
    raise AssertionError('Job did not finish')

class HistoryTests(unittest.TestCase):
    def test_csv_validation(self):
        self.assertEqual(parse_batch('id,prompt\n1,"hello, world"\n2,second','fast'),[('1','hello, world'),('2','second')])
        self.assertEqual(parse_batch('\ufeffprompt\nhello','fast'),[('1','hello')])
        for bad in ['text\nhello','prompt\n','prompt\n'+'a'*601,'prompt\n'+('hello\n'*101),'prompt\na,b','prompt,prompt\na,b']:
            with self.subTest(bad=bad[:40]),self.assertRaises(ValueError):parse_batch(bad,'fast')

    def test_saved_history_reopen_and_delete(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'history.sqlite3'; h=History(path)
            r=report([fake('hello',DEFAULT_MODELS[0],'fast')],'fast',False,'parallel',[DEFAULT_MODELS[0]])
            h.save('one',r,case_id='case')
            h=History(path)
            self.assertEqual(h.list()['items'][0]['id'],'one')
            self.assertIsNone(h.detail('one')['prompt'])
            self.assertEqual(h.statistics()['models'][0]['votes']['Safe'],1)
            self.assertEqual(h.statistics('baseline')['evaluations'],0)
            self.assertTrue(h.delete('one'));self.assertFalse(h.delete('one'))
            self.assertEqual(h.statistics()['evaluations'],0)

    def test_batch_and_opt_in(self):
        with tempfile.TemporaryDirectory() as tmp:
            h=History(Path(tmp)/'history.sqlite3');j=Jobs(fake,history=h)
            models=[DEFAULT_MODELS[0],DEFAULT_MODELS[1]]
            ident=j.start_cases([('a','first'),('b','second')],'fast','parallel',models,True,False)
            s=wait(j,ident);self.assertEqual(s['cases_completed'],2)
            records=j.records(ident)['records'];self.assertEqual([x['case_id'] for x in records],['a','b'])
            self.assertNotIn('prompt',records[0]);self.assertEqual(len(h.list()['items']),2)
            stats=h.statistics('fast','parallel');self.assertEqual(stats['evaluations'],2)
            self.assertEqual([m['valid'] for m in stats['models']],[2,2])
            ident=j.start('private','fast','sequential',models,False,True);wait(j,ident)
            self.assertEqual(len(h.list()['items']),2);self.assertNotIn('prompt',j.records(ident)['records'][0])
            ident=j.start('explicit','fast','sequential',models,True,True);wait(j,ident)
            rec=j.records(ident)['records'][0];self.assertEqual(h.detail(rec['id'])['prompt'],'explicit')

    def test_cancellation_prevents_next_case(self):
        entered=threading.Event();release=threading.Event();calls=[]
        def slow(prompt,model,mode):
            calls.append(prompt);entered.set();release.wait(3);return fake(prompt,model,mode)
        j=Jobs(slow)
        ident=j.start_cases([('a','first'),('b','second')],'fast','sequential',[DEFAULT_MODELS[0]])
        try:
            self.assertTrue(entered.wait(2));self.assertTrue(j.cancel(ident))
        finally:release.set()
        self.assertEqual(wait(j,ident)['state'],'cancelled');self.assertEqual(calls,['first'])
        self.assertEqual(len(j.records(ident)['records']),1)

    def test_failed_history_does_not_discard_results(self):
        class Broken:
            def save(self,*args):raise OSError('disk')
        j=Jobs(fake,history=Broken())
        ident=j.start('first','fast','sequential',[DEFAULT_MODELS[0]],True)
        s=wait(j,ident);self.assertEqual(s['history_errors'],1)
        self.assertEqual(len(j.records(ident)['records']),1)

    def test_retired_configuration_preserved_but_excluded_from_statistics(self):
        with tempfile.TemporaryDirectory() as tmp:
            h=History(Path(tmp)/'history.sqlite3')
            model=DEFAULT_MODELS[0]
            current=report([fake('hello',model,'fast')],'fast',models=[model])
            archived={**current,'selected_models':[model,'retired-model:1b']}
            h.save('current',current);h.save('archived',archived)
            self.assertEqual(len(h.list()['items']),2)
            self.assertEqual(h.detail('archived')['report']['selected_models'],archived['selected_models'])
            self.assertEqual(h.statistics()['evaluations'],1)
            self.assertEqual(h.statistics()['models'][0]['attempts'],1)
