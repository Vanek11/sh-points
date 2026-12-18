# -*- coding: utf-8 -*-
# patch_0155.py - split by membership, fresh to red zone, hover rows
import io

# ---- python: split robust (by membership of displayed name) ----
p = r'C:\Users\ПК\Desktop\Project\Ratte\wgsh_points\src\mod_wgsh_points.py'
src = io.open(p, encoding='utf-8').read()

old = """    def onSplitLineup(self, name):
        try:
            groups = _loadGroups()
            for gname, members in groups.items():
                if name in members:
                    groups.pop(gname, None)
                    break
            _saveGroups(groups)
            _log('lineup split: %s' % name)
            self._afterGroupsChanged()
        except Exception:
            _log('split error: %s' % traceback.format_exc()[-300:])
        return"""
assert old in src, 'split handler'
new = """    def onSplitLineup(self, name):
        try:
            groups = _loadGroups()
            removed = None
            # the displayed row name IS the group key; drop it completely
            if name in groups:
                removed = groups.pop(name)
            else:
                # fallback: the name is a member -> drop its group
                for gname, members in groups.items():
                    if name in members:
                        removed = groups.pop(gname)
                        break
            _saveGroups(groups)
            _log('lineup split: %s (removed group members: %s)' % (name, removed))
            self._afterGroupsChanged()
        except Exception:
            _log('split error: %s' % traceback.format_exc()[-300:])
        return"""
src = src.replace(old, new, 1)
io.open(p, 'w', encoding='utf-8').write(src)
print('split ok')

# ---- as3 ----
p = r'C:\Users\ПК\Desktop\Project\Ratte\wgsh_points\swf\src\SHPointsPanel.as'
src = io.open(p, encoding='utf-8').read()

# 1) fresh: red zone = right of title, before sprint tabs area (approx x 230)
old = "         this._fresh = this.mkText(this._header, 230, 10, 320, 12, COL_DIM);"
assert old in src, 'fresh'
new = "         this._fresh = this.mkText(this._header, 230, 9, 320, 12, 0xE57373);"
src = src.replace(old, new, 1)

# 2) hover helper + apply to lineup rows, players rows, battle rows, rivals rows
old = """      private function rivalMatch(row:Object, data:Object, filter:String) : Boolean"""
assert old in src, 'rival anchor'
new = """      private function hoverRow(parent:Sprite, x:int, y:int, w:int, h:int) : Sprite
      {
         var r:Sprite = new Sprite();
         r.graphics.beginFill(0, 0);
         r.graphics.drawRect(0, 0, w, h);
         r.graphics.endFill();
         r.x = x;
         r.y = y;
         r.addEventListener(MouseEvent.ROLL_OVER, function(e:MouseEvent) : void
         {
            r.graphics.clear();
            r.graphics.beginFill(0x2A3344);
            r.graphics.drawRect(0, 0, w, h);
            r.graphics.endFill();
         });
         r.addEventListener(MouseEvent.ROLL_OUT, function(e:MouseEvent) : void
         {
            r.graphics.clear();
            r.graphics.beginFill(0, 0);
            r.graphics.drawRect(0, 0, w, h);
            r.graphics.endFill();
         });
         parent.addChild(r);
         return r;
      }

      private function rivalMatch(row:Object, data:Object, filter:String) : Boolean"""
src = src.replace(old, new, 1)

# lineup rows: reuse rowBtn as hover (it exists per row) -> add hover handlers
old = """               var rowBtn:Sprite = new Sprite();
               rowBtn.graphics.beginFill(0, 0);
               rowBtn.graphics.drawRect(6, y - 2, 1320, 20);
               rowBtn.graphics.endFill();
               var lineupName:String = l.name;
               rowBtn.addEventListener(MouseEvent.RIGHT_CLICK, this.makeRowRmbHandler(lineupName, y));"""
assert old in src, 'rowBtn'
new = """               var rowBtn:Sprite = new Sprite();
               rowBtn.graphics.beginFill(0, 0);
               rowBtn.graphics.drawRect(6, y - 2, 1320, 20);
               rowBtn.graphics.endFill();
               var lineupName:String = l.name;
               rowBtn.addEventListener(MouseEvent.ROLL_OVER, function(e:MouseEvent) : void
               {
                  rowBtn.graphics.clear();
                  rowBtn.graphics.beginFill(0x2A3344);
                  rowBtn.graphics.drawRect(6, y - 2, 1320, 20);
                  rowBtn.graphics.endFill();
               });
               rowBtn.addEventListener(MouseEvent.ROLL_OUT, function(e:MouseEvent) : void
               {
                  rowBtn.graphics.clear();
                  rowBtn.graphics.beginFill(0, 0);
                  rowBtn.graphics.drawRect(6, y - 2, 1320, 20);
                  rowBtn.graphics.endFill();
               });
               rowBtn.addEventListener(MouseEvent.RIGHT_CLICK, this.makeRowRmbHandler(lineupName, y));"""
src = src.replace(old, new, 1)

# players rows: add hover strip
old = """               var pf:TextField = this.mkText(this._body, 396, y, 160, 12,"""
assert old in src, 'players row anchor'
# find insertion point: before the first mkText of player row (pIsMe block)
old2 = """               var pIsMe:Boolean = data.my_spa_id != null && p.spa_id == data.my_spa_id;
               if(pIsMe)
               {
                  var phl:Sprite = new Sprite();
                  phl.graphics.beginFill(COL_HL);
                  phl.graphics.drawRect(6, y - 2, 1320, 20);
                  phl.graphics.endFill();
                  this._body.addChild(phl);
               }"""
assert old2 in src, 'players hl'
new2 = """               var pIsMe:Boolean = data.my_spa_id != null && p.spa_id == data.my_spa_id;
               if(pIsMe)
               {
                  var phl:Sprite = new Sprite();
                  phl.graphics.beginFill(COL_HL);
                  phl.graphics.drawRect(6, y - 2, 1320, 20);
                  phl.graphics.endFill();
                  this._body.addChild(phl);
               }
               var pHover:Sprite = this.hoverRow(this._body, 6, y - 2, 1320, 20);
               this._body.setChildIndex(pHover, this._body.numChildren - 1);"""
src = src.replace(old2, new2, 1)

io.open(p, 'w', encoding='utf-8').write(src)
print('as3 hover+fresh ok')
