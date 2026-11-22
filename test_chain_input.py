import struct,unittest
from chain_input import Parser,packet,direction,Keyboard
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
  keyboard.update({'RIGHT'});keyboard.update({'RIGHT'});keyboard.update({'ENTER'});keyboard.update(set())
  self.assertEqual(events,[('RIGHT',1),('RIGHT',0),('ENTER',1),('ENTER',0)])
if __name__=='__main__':unittest.main()
