import struct,unittest
from chain_input import Parser,packet,direction,Keyboard,button_bindings,validate_button_bindings
class Tests(unittest.TestCase):
 def test_packets_and_noise(self):
  parser=Parser();raw=bytes.fromhex('aa550400fffe030055aa')
  self.assertEqual(parser.feed(b'junk'+raw[:5]),[])
  self.assertEqual(parser.feed(raw[5:]),[(255,254,b'\x03')])
  bad=bytearray(raw);bad[-3]^=1
  self.assertEqual(parser.feed(bad+packet(2,0xe1,b'\1')),[(2,0xe1,b'\1')])
 def test_direction_and_deadzone(self):
  for x,y,wanted in [(0,0,None),(90,0,'RIGHT'),(-90,0,'LEFT'),(0,90,'DOWN'),(0,-90,'UP'),(20,20,None)]:
   self.assertEqual(direction(x,y),wanted)
  self.assertEqual(direction(32,0,'RIGHT'),'RIGHT')
  self.assertIsNone(direction(10,0,'RIGHT'))
 def test_keyboard_releases_and_does_not_repeat_press(self):
  keyboard=Keyboard.__new__(Keyboard);keyboard.held=set();keyboard.since={};keyboard.repeat={};keyboard.kernel_repeat=True
  events=[];keyboard.emit=lambda key,state:events.append((key,state))
  keyboard.update({106});keyboard.update({106});keyboard.update({30});keyboard.update(set())
  self.assertEqual(events,[(106,1),(106,0),(30,1),(30,0)])
 def test_existing_config_and_custom_keys(self):
  self.assertEqual(button_bindings({'enter_id':4,'esc_id':3},[3,4]),[(4,28),(3,1)])
  custom={'buttons':[{'id':3,'key':30},{'id':4,'key':57}]}
  self.assertEqual(button_bindings(custom,[3,4]),[(3,30),(4,57)])
  with self.assertRaises(ValueError):validate_button_bindings([(3,30),(3,57)],[3,4])
if __name__=='__main__':unittest.main()
