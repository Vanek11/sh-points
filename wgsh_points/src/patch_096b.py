# -*- coding: utf-8 -*-
# patch_096b.py - finish battles size buttons + battle size handler
import io

p = r'C:\Users\ПК\Desktop\Project\Ratte\wgsh_points\swf\src\SHPointsPanel.as'
src = io.open(p, encoding='utf-8').read()

old = """               // size buttons below
            }
            y = by + 28;"""
assert old in src, 'placeholder'
new = """               var bSizes:Array = [5, 10, 25];
               for(var bsi:int = 0; bsi < bSizes.length; bsi++)
               {
                  var bsz:int = bSizes[bsi];
                  var bszActive:Boolean = this._battlePageSize == bsz;
                  this.mkButton(this._body, 240 + bsi * 40, by, 34, 20, "" + bsz, this.makeBattleSizeHandler(bsz), bszActive);
               }
            }
            y = by + 28;"""
src = src.replace(old, new, 1)

old = """      private function makePlayerSizeHandler(sz:int) : Function"""
assert old in src, 'player handler anchor'
new = """      private function makeBattleSizeHandler(sz:int) : Function
      {
         var self:SHPointsPanel = this;
         return function() : void
         {
            self._battlePageSize = sz;
            self._battlePage = 0;
            if(self._lastData != null)
            {
               self.renderAll(self._lastData);
            }
         };
      }

      private function makePlayerSizeHandler(sz:int) : Function"""
src = src.replace(old, new, 1)

io.open(p, 'w', encoding='utf-8').write(src)
print('096b ok')
