# -*- coding: utf-8 -*-
# patch_0130.py - matrix section (prime x lineup) in SWF panel
import io

p = r'C:\Users\ПК\Desktop\Project\Ratte\wgsh_points\swf\src\SHPointsPanel.as'
src = io.open(p, encoding='utf-8').read()

# 1) open defaults add matrix
old = """      private var _open:Object = {lineups:true, players:true, battles:true, clans:false, season:false, clan:false};"""
assert old in src, 'open defaults'
new = """      private var _open:Object = {lineups:true, players:true, battles:true, clans:false, season:false, clan:false, matrix:false};"""
src = src.replace(old, new, 1)

# 2) tab: insert [Матрица] after [Составы], shift others
old = """         this.mkButton(this._tabs, 180, 4, 110, 18, "Составы", function() : void
         {
            gotoSection("lineups");
         });
         this.mkButton(this._tabs, 296, 4, 110, 18, "Игроки", function() : void
         {
            gotoSection("players");
         });
         this.mkButton(this._tabs, 412, 4, 110, 18, "Бои", function() : void
         {
            gotoSection("battles");
         });
         this.mkButton(this._tabs, 528, 4, 110, 18, "Кланы", function() : void
         {
            gotoSection("clans_top");
         });
         this.mkButton(this._tabs, 644, 4, 90, 18, "Сезон", function() : void
         {
            gotoSection("season");
         });
         this.mkButton(this._tabs, 740, 4, 90, 18, "Клан", function() : void
         {
            gotoSection("clan");
         });"""
assert old in src, 'tabs'
new = """         this.mkButton(this._tabs, 180, 4, 108, 18, "Составы", function() : void
         {
            gotoSection("lineups");
         });
         this.mkButton(this._tabs, 294, 4, 96, 18, "Матрица", function() : void
         {
            gotoSection("matrix");
         });
         this.mkButton(this._tabs, 396, 4, 96, 18, "Игроки", function() : void
         {
            gotoSection("players");
         });
         this.mkButton(this._tabs, 498, 4, 96, 18, "Бои", function() : void
         {
            gotoSection("battles");
         });
         this.mkButton(this._tabs, 600, 4, 96, 18, "Кланы", function() : void
         {
            gotoSection("clans_top");
         });
         this.mkButton(this._tabs, 702, 4, 84, 18, "Сезон", function() : void
         {
            gotoSection("season");
         });
         this.mkButton(this._tabs, 792, 4, 84, 18, "Клан", function() : void
         {
            gotoSection("clan");
         });"""
src = src.replace(old, new, 1)

# 3) matrix section: insert after lineups section close, before players sectionY
old = """         // ---- players ----
         var players:Object = data.players != null ? data.players : [];
         var totalPages:int = Math.max(1, Math.ceil(players.length / this._playerPageSize));
         if(this._playerPage >= totalPages)
         {
            this._playerPage = totalPages - 1;
         }
         if(players.length > 0)
         y = this.renderSectionHeader(this._body, y, "Игроки клана (" + players.length + ")", "players");"""
assert old in src, 'players anchor'
new = """         // ---- matrix (prime x lineup) ----
         var keys:Object = data.keys != null ? data.keys : [];
         this._sectionY["matrix"] = y;
         y = this.renderSectionHeader(this._body, y, "Матрица праймов (праймов: " + keys.length + ", составов: " + lineups.length + ")", "matrix");
         if(this._open.matrix && lineups.length > 0 && keys.length > 0)
         {
            var nameW:int = 150;
            var mCount:int = lineups.length;
            var colW:int = Math.max(46, Math.min(150, Math.floor((1100 - nameW) / mCount)));
            this.mkText(this._body, 14, y, nameW - 6, 10, COL_DIM).htmlText = "Прайм \\\\ Состав";
            for(var mi:int = 0; mi < mCount; mi++)
            {
               var ml:Object = lineups[mi];
               var shortName:String = ml.name.length > Math.floor(colW / 6) ? ml.name.substr(0, Math.floor(colW / 6)) : ml.name;
               var mtxIsMe:Boolean = ml.name == data.my_commander;
               this.mkText(this._body, nameW + mi * colW, y, colW - 4, 10, mtxIsMe ? 0xFFD700 : COL_DIM, mtxIsMe).htmlText = shortName;
            }
            y += 14;
            var totalRow:Object = {};
            for(var ki:int = 0; ki < keys.length; ki++)
            {
               var kObj:Object = keys[ki];
               var lbl:TextField = this.mkText(this._body, 14, y, nameW - 6, 11, COL_TEXT);
               lbl.htmlText = kObj.label;
               var primeSum:Number = 0;
               for(var lj:int = 0; lj < mCount; lj++)
               {
                  var lc:Object = lineups[lj];
                  var val:Object = lc.fame_by_key != null ? lc.fame_by_key[kObj.key] : null;
                  if(val != null)
                  {
                     primeSum = primeSum + Number(val);
                  }
                  var cellX:int = nameW + lj * colW;
                  var cell:TextField = this.mkText(this._body, cellX, y, colW - 4, 11, val == null ? 0x3A414D : (Number(val) >= 0 ? COL_POS : COL_NEG));
                  cell.htmlText = val == null ? "·" : this.fmt(val, true);
               }
               this.mkText(this._body, nameW - 46, y, 44, 11, COL_DIM).htmlText = this.fmt(primeSum, true);
               totalRow[kObj.key] = primeSum;
               if(ki % 2 == 1)
               {
                  var stripe:Sprite = new Sprite();
                  stripe.graphics.beginFill(0x181C24);
                  stripe.graphics.drawRect(6, y - 2, 1108, 16);
                  stripe.graphics.endFill();
                  this._body.addChildAt(stripe, 0);
               }
               y += 17;
            }
            this.mkText(this._body, 14, y, nameW - 6, 11, COL_ACC, true).htmlText = "Σ по прайму";
            for(var tj:int = 0; tj < mCount; tj++)
            {
               var tl:Object = lineups[tj];
               var tIsMe:Boolean = tl.name == data.my_commander;
               var ttf:TextField = this.mkText(this._body, nameW + tj * colW, y, colW - 4, 11, tIsMe ? 0xFFD700 : COL_ACC, true);
               ttf.htmlText = this.fmt(tl.fame, true);
            }
            this.mkText(this._body, nameW - 46, y, 44, 11, COL_ACC).htmlText = "";
            y += 18;
         }

         // ---- players ----
         var players:Object = data.players != null ? data.players : [];
         var totalPages:int = Math.max(1, Math.ceil(players.length / this._playerPageSize));
         if(this._playerPage >= totalPages)
         {
            this._playerPage = totalPages - 1;
         }
         if(players.length > 0)
         y = this.renderSectionHeader(this._body, y, "Игроки клана (" + players.length + ")", "players");"""
src = src.replace(old, new, 1)

io.open(p, 'w', encoding='utf-8').write(src)
print('matrix ok')
