# -*- coding: utf-8 -*-
# patch_0131b.py - as3 fixes with exact anchors
import io

p = r'C:\Users\ПК\Desktop\Project\Ratte\wgsh_points\swf\src\SHPointsPanel.as'
src = io.open(p, encoding='utf-8').read()

old = """            var t:TextField = this.mkText(btn, 0, 2, 64, 11, active ? 0xFFFFFF : 0xBFE3FF, active);
            t.htmlText = "<p align='center'>" + tab.label + "</p>";
            btn.addEventListener(MouseEvent.CLICK, function(e:MouseEvent) : void
            {
               if(onSelectSprint != null)
               {
                  onSelectSprint(num);
               }
            });
            this._sprintTabs.addChild(btn);"""
assert old in src, 'sprint tab block'
new = """            var t:TextField = this.mkText(btn, 0, 2, 64, 11, active ? 0xFFFFFF : 0xBFE3FF, active);
            var shortLabel:String = String(tab.label).split(" ")[0];
            t.htmlText = "<p align='center'>" + shortLabel + "</p>";
            btn.addEventListener(MouseEvent.CLICK, this.makeSprintTabHandler(num));
            this._sprintTabs.addChild(btn);"""
src = src.replace(old, new, 1)

old = """      private function renderSprintTabs(data:Object) : void"""
assert old in src, 'renderSprintTabs anchor'
new = """      private function makeSprintTabHandler(num:int) : Function
      {
         var self:SHPointsPanel = this;
         return function(e:MouseEvent) : void
         {
            if(self.onSelectSprint != null)
            {
               self.onSelectSprint(num);
            }
         };
      }

      private function renderSprintTabs(data:Object) : void"""
src = src.replace(old, new, 1)

# section tabs shift (current xs: 180/296/412/528/644/740 w90)
old = "         this.mkButton(this._tabs, 180, 4, 110, 18,"
assert old in src, 'tab 1'
src = src.replace(old, "         this.mkButton(this._tabs, 214, 4, 108, 18,", 1)
old = "         this.mkButton(this._tabs, 294, 4, 96, 18,"
assert old in src, 'tab 2'
src = src.replace(old, "         this.mkButton(this._tabs, 328, 4, 96, 18,", 1)
old = "         this.mkButton(this._tabs, 396, 4, 96, 18,"
assert old in src, 'tab 3'
src = src.replace(old, "         this.mkButton(this._tabs, 430, 4, 96, 18,", 1)
old = "         this.mkButton(this._tabs, 498, 4, 96, 18,"
assert old in src, 'tab 4'
src = src.replace(old, "         this.mkButton(this._tabs, 532, 4, 96, 18,", 1)
old = "         this.mkButton(this._tabs, 600, 4, 96, 18,"
assert old in src, 'tab 5'
src = src.replace(old, "         this.mkButton(this._tabs, 634, 4, 96, 18,", 1)
old = "         this.mkButton(this._tabs, 702, 4, 84, 18,"
assert old in src, 'tab 6'
src = src.replace(old, "         this.mkButton(this._tabs, 736, 4, 84, 18,", 1)
old = "         this.mkButton(this._tabs, 792, 4, 84, 18,"
assert old in src, 'tab 7'
src = src.replace(old, "         this.mkButton(this._tabs, 826, 4, 84, 18,", 1)

io.open(p, 'w', encoding='utf-8').write(src)
print('as3 0131 ok')
