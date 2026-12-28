import unittest
from autoref.desk import reconcile
from tests import test_engine

class MissingOrder(unittest.TestCase):
    def setUp(self):
        fixture=test_engine.Match()
        fixture.setUp()
        self.r=fixture.r
        self.r.manual(True)
        self.r.s['first']={}
        self.rows=[['','','blue' if k.endswith('A') else 'red'] for k in self.r.c['draft'].split()]+[['','','blue']]
        self.data=dict(rows=self.rows,first=dict(pick='blue',ban='blue'),revision=reconcile.revision(self.r))
    def test_no_defaults(self):
        self.data['first'].pop('ban')
        with self.assertRaises(ValueError):reconcile.apply(self.r,self.data)
        self.assertFalse(self.r.s['first'])
    def test_preview_then_resume(self):
        self.assertEqual(reconcile.plan(self.r,self.data)[1]['target'],('draft','ban','blue'))
        self.assertFalse(self.r.s['first'])
        reconcile.apply(self.r,self.data)
        self.assertTrue(self.r.s['manual'])
        self.r.manual(False)
        self.assertEqual(self.r.s['turn'],'blue')
    def test_partial(self):
        self.r.s['first']={'pick':'red'}
        self.data['revision']=reconcile.revision(self.r)
        reconcile.apply(self.r,self.data)
        self.assertEqual(self.r.s['first']['pick'],'red')
    def test_active(self):
        self.r.s['room_view']={'status':'playing'}
        self.data['revision']=reconcile.revision(self.r)
        with self.assertRaises(ValueError):reconcile.apply(self.r,self.data)
        self.assertFalse(self.r.s['first'])
