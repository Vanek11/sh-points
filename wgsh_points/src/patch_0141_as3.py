# -*- coding: utf-8 -*-
# patch_0141_as3.py - menu height with split, conditional gold, fresh position, matrix zeros
import io

p = r'C:\Users\ПК\Desktop\Project\Ratte\wgsh_points\swf\src\SHPointsPanel.as'
src = io.open(p, encoding='utf-8').read()

# 1) showMenuList: count split item in height
old = """         var rows:int = chooser ? 0 : 2;
         if(chooser)
         {
            var lineups:Object = this._lastData != null && this._lastData.lineups != null ? this._lastData.lineups : [];
            for(var i:int = 0; i < lineups.length; i++)
            {
               if(lineups[i].name != name)
               {
                  rows++;
               }
            }
         }
         var h:int = 30 + rows * 24 + 8;"""
assert old in src, 'menu rows'
new = """         var rows:int = chooser ? 0 : 2;
         if(!chooser && this.lineupMembers(name) > 1)
         {
            rows = 3;
         }
         if(chooser)
         {
            var lineups:Object = this._lastData != null && this._lastData.lineups != null ? this._lastData.lineups : [];
            for(var i:int = 0; i < lineups.length; i++)
            {
               if(lineups[i].name != name)
               {
                  rows++;
               }
            }
         }
         var h:int = 30 + rows * 24 + 8;"""
src = src.replace(old, new, 1)

# 2) lineup name color: gold only for my group
old = """               this.mkText(this._body, cols[0].x + (isMe ? 18 : 0), y, cols[0].w - (isMe ? 18 : 0), 12, 0xFFD700).htmlText = l.name;"""
assert old in src, 'name gold'
new = """               this.mkText(this._body, cols[0].x + (isMe ? 18 : 0), y, cols[0].w - (isMe ? 18 : 0), 12, isMe ? 0xFFD700 : COL_TEXT).htmlText = l.name;"""
src = src.replace(old, new, 1)

# 3) fresh text: left of the refresh button
old = "         this._fresh = this.mkText(this._header, 1020, 10, 300, 12, COL_DIM);"
assert old in src, 'fresh x'
new = "         this._fresh = this.mkText(this._header, 990, 10, 180, 12, COL_DIM);"
src = src.replace(old, new, 1)

# 4) journalOnly: no fame_by_key/keys (matrix shows dots, not zeros)
old = """            entry['battles'] += 1
            if jl.get('result') == 'victory':
                entry['wins'] += 1
            key = _primeKey(jf)
            keysSet.add(key)
            battleRows.append({"""
assert old in src, 'journalOnly loop'
new = """            entry['battles'] += 1
            if jl.get('result') == 'victory':
                entry['wins'] += 1
            battleRows.append({"""
src = src.replace(old, new, 1)

io.open(p, 'w', encoding='utf-8').write(src)
print('as3+py 0141 fixes ok')
