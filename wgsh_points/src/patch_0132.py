# -*- coding: utf-8 -*-
# patch_0132.py - matrix day-grouping (python), panel 1344x704, sprint tab fixes
import io

# ================= python: prime key = session night =================
p = r'C:\Users\ПК\Desktop\Project\Ratte\wgsh_points\src\mod_wgsh_points.py'
src = io.open(p, encoding='utf-8').read()

old = """def _primeKey(finishedAtLocal):
    \"\"\"2h bucket label for a battle (local time of combat log timestamp).\"\"\"
    try:
        lt = time.localtime(finishedAtLocal)
        bucket = (lt.tm_hour // 2) * 2
        return '%02d-%02d.%02d' % (lt.tm_mon, lt.tm_mday, bucket)
    except Exception:
        return '?'"""
assert old in src, 'primeKey'
new = """def _primeKey(finishedAtLocal):
    \"\"\"Session-night key: battles 00:00-11:59 local belong to the previous
    evening's prime, so one prime night = one key (date of start).\"\"\"
    try:
        lt = time.localtime(finishedAtLocal - 6 * 3600)
        return '%02d-%02d' % (lt.tm_mon, lt.tm_mday)
    except Exception:
        return '?'"""
src = src.replace(old, new, 1)

old = """def _primeLabel(key):
    try:
        mon, day, hour = key.split('.')
        return '%s.%s %s:00' % (day, mon, hour)
    except Exception:
        return key"""
assert old in src, 'primeLabel'
new = """def _primeLabel(key):
    try:
        mon, day = key.split('.')
        return '%s.%s' % (day, mon)
    except Exception:
        return key"""
src = src.replace(old, new, 1)

io.open(p, 'w', encoding='utf-8').write(src)
print('python session keys ok')

# ================= AS3 =================
p = r'C:\Users\ПК\Desktop\Project\Ratte\wgsh_points\swf\src\SHPointsPanel.as'
src = io.open(p, encoding='utf-8').read()

# 1) panel size 1344x704
old = """         this._bg.graphics.drawRect(0, 0, 1120, 640);"""
assert old in src, 'bg size'
new = """         this._bg.graphics.drawRect(0, 0, 1344, 704);"""
src = src.replace(old, new, 1)

old = """         this._header.graphics.drawRect(0, 0, 1120, 34);"""
assert old in src, 'header width'
new = """         this._header.graphics.drawRect(0, 0, 1344, 34);"""
src = src.replace(old, new, 1)

old = """         this._body.scrollRect = new Rectangle(0, 0, 1120, BODY_H);"""
assert old in src, 'body rect'
new = """         this._body.scrollRect = new Rectangle(0, 0, 1344, BODY_H);"""
src = src.replace(old, new, 1)

# centerOnScreen constants
old = """         var k:Number = Math.min(1, (sw - 24) / 1120, (sh - 90) / 640);"""
assert old in src, 'center k'
new = """         var k:Number = Math.min(1, (sw - 24) / 1344, (sh - 90) / 704);"""
src = src.replace(old, new, 1)
old = """         var w:Number = 1120 * k;
         var h:Number = 640 * k;"""
assert old in src, 'center wh'
new = """         var w:Number = 1344 * k;
         var h:Number = 704 * k;"""
src = src.replace(old, new, 1)

# track/x positions
old = "         track.x = 1110;"
assert old in src, 'track x'
new = "         track.x = 1334;"
src = src.replace(old, new, 1)
old = "         this._thumb.x = 1110;"
assert old in src, 'thumb x'
new = "         this._thumb.x = 1334;"
src = src.replace(old, new, 1)

# scroll rect widths
old = "         this._body.scrollRect = new Rectangle(0, 0, 1120, BODY_H);"
assert old in src, 'scroll rect'
new = "         this._body.scrollRect = new Rectangle(0, 0, 1344, BODY_H);"
src = src.replace(old, new, 1)

# 2) sprint tab handlers: factory + short labels (exact current code)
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
assert old in src, 'rst anchor'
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

# 3) section tabs shift (wider panel): xs 212->300, 326->428, 428->530, 530->632, 632->734, 734->836, 822->926
repl = [
 ("this.mkButton(this._tabs, 212, 4, 108, 18,", "this.mkButton(this._tabs, 300, 4, 118, 18,"),
 ("this.mkButton(this._tabs, 326, 4, 96, 18,",  "this.mkButton(this._tabs, 424, 4, 100, 18,"),
 ("this.mkButton(this._tabs, 428, 4, 96, 18,",  "this.mkButton(this._tabs, 530, 4, 100, 18,"),
 ("this.mkButton(this._tabs, 530, 4, 96, 18,",  "this.mkButton(this._tabs, 636, 4, 100, 18,"),
 ("this.mkButton(this._tabs, 632, 4, 96, 18,",  "this.mkButton(this._tabs, 742, 4, 100, 18,"),
 ("this.mkButton(this._tabs, 734, 4, 84, 18,",  "this.mkButton(this._tabs, 848, 4, 96, 18,"),
 ("this.mkButton(this._tabs, 822, 4, 84, 18,",  "this.mkButton(this._tabs, 950, 4, 96, 18,"),
]
for old, new in repl:
    assert old in src, old
    src = src.replace(old, new, 1)

# 4) fresh indicator position (header right, before buttons)
old = "         this._fresh = this.mkText(this._header, 620, 10, 300, 12, COL_DIM);"
assert old in src, 'fresh x'
new = "         this._fresh = this.mkText(this._header, 880, 10, 300, 12, COL_DIM);"
src = src.replace(old, new, 1)

io.open(p, 'w', encoding='utf-8').write(src)
print('as3 0132 ok')
