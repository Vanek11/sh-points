# -*- coding: utf-8 -*-
# patch_0150_as3.py - rivals section: per-clan table + elo grouping + lineup filter
import io

p = r'C:\Users\ПК\Desktop\Project\Ratte\wgsh_points\swf\src\SHPointsPanel.as'
src = io.open(p, encoding='utf-8').read()

# 1) state + open default
old = """      private var _open:Object = {lineups:true, players:true, battles:true, clans:false, season:false, clan:false, matrix:false};"""
assert old in src, 'open defaults'
new = """      private var _open:Object = {lineups:true, players:true, battles:true, clans:false, season:false, clan:false, matrix:false, rivals:false};
      private var _rivalFilter:String = null;"""
src = src.replace(old, new, 1)

# 2) tab [Соперники] after [Бои], shift the rest
old = """         this.mkButton(this._tabs, 530, 4, 96, 18, "Бои", function() : void
         {
            gotoSection("battles");
         });
         this.mkButton(this._tabs, 632, 4, 96, 18, "Кланы", function() : void
         {
            gotoSection("clans_top");
         });
         this.mkButton(this._tabs, 734, 4, 84, 18, "Сезон", function() : void
         {
            gotoSection("season");
         });
         this.mkButton(this._tabs, 826, 4, 84, 18, "Клан", function() : void
         {
            gotoSection("clan");
         });"""
assert old in src, 'tabs block'
new = """         this.mkButton(this._tabs, 530, 4, 96, 18, "Бои", function() : void
         {
            gotoSection("battles");
         });
         this.mkButton(this._tabs, 632, 4, 108, 18, "Соперники", function() : void
         {
            gotoSection("rivals");
         });
         this.mkButton(this._tabs, 746, 4, 96, 18, "Кланы", function() : void
         {
            gotoSection("clans_top");
         });
         this.mkButton(this._tabs, 848, 4, 84, 18, "Сезон", function() : void
         {
            gotoSection("season");
         });
         this.mkButton(this._tabs, 938, 4, 84, 18, "Клан", function() : void
         {
            gotoSection("clan");
         });"""
src = src.replace(old, new, 1)

# 3) fmtDur helper
old = """      private function fmtDate(unix:Object) : String"""
assert old in src, 'fmtDate anchor'
new = """      private function fmtDur(sec:Object) : String
      {
         if(sec == null)
         {
            return "-";
         }
         var s:int = int(Number(sec));
         return Math.floor(s / 60) + ":" + (s % 60 < 10 ? "0" : "") + (s % 60);
      }

      private function fmtDate(unix:Object) : String"""
src = src.replace(old, new, 1)

# 4) rivals section: insert before clans top section
old = """         // ---- clans top (current sprint) ----
         var clansTop:Object = data.clans_top != null ? data.clans_top : [];
         this._sectionY["clans_top"] = y;"""
assert old in src, 'clans anchor'
new = """         // ---- rivals ----
         var rawB:Object = data.raw_battles != null ? data.raw_battles : [];
         var eloMap:Object = data.elo_by_clan != null ? data.elo_by_clan : {};
         this._sectionY["rivals"] = y;
         var rivalsTitle:String = "Соперники";
         var rvTotal:int = 0;
         for(var rb0:int = 0; rb0 < rawB.length; rb0++)
         {
            if(this.rivalMatch(rawB[rb0], data, _rivalFilter))
            {
               rvTotal++;
            }
         }
         y = this.renderSectionHeader(this._body, y, rivalsTitle + " (боёв: " + rvTotal + ")", "rivals");
         if(this._open.rivals && rawB.length > 0)
         {
            this.mkButton(this._body, 14, y, 90, 20, "Все бои", function() : void
            {
               setRivalFilter(null);
            }, _rivalFilter == null);
            var fx:int = 110;
            var lineupsF:Object = data.lineups != null ? data.lineups : [];
            for(var fi:int = 0; fi < lineupsF.length; fi++)
            {
               var fl:Object = lineupsF[fi];
               this.mkButton(this._body, fx, y, Math.min(180, 60 + fl.name.length * 7), 20, fl.name, function(fn:String) : Function
               {
                  return function() : void
                  {
                     setRivalFilter(fn);
                  };
               }(fl.name), _rivalFilter == fl.name);
               fx += Math.min(180, 66 + fl.name.length * 7) + 6;
            }
            y += 26;

            var perClan:Object = {};
            var perElo:Object = {};
            var totB:int = 0;
            var totW:int = 0;
            var totD:int = 0;
            for(var ri:int = 0; ri < rawB.length; ri++)
            {
               var rr:Object = rawB[ri];
               if(!this.rivalMatch(rr, data, _rivalFilter))
               {
                  continue;
               }
               totB++;
               totW += rr.result == "win" ? 1 : 0;
               totD += int(rr.dur);
               var pc:Object = perClan[rr.enemy] != null ? perClan[rr.enemy] : {b:0, w:0, d:0};
               pc.b++;
               pc.w += rr.result == "win" ? 1 : 0;
               pc.d += int(rr.dur);
               perClan[rr.enemy] = pc;
               var eloVal:Number = rr.enemy_id != null && eloMap[rr.enemy_id] != null ? Number(eloMap[rr.enemy_id]) : NaN;
               var bucket:String = isNaN(eloVal) ? "?" : (Math.floor(eloVal / 100) * 100 + "-" + (Math.floor(eloVal / 100) * 100 + 99));
               var pe:Object = perElo[bucket] != null ? perElo[bucket] : {b:0, w:0, d:0};
               pe.b++;
               pe.w += rr.result == "win" ? 1 : 0;
               pe.d += int(rr.dur);
               perElo[bucket] = pe;
            }

            this.mkText(this._body, 14, y, 400, 12, COL_ACC, true).htmlText = "Бои против кланов";
            y += 18;
            this.mkText(this._body, 14, y, 60, 11, COL_DIM).htmlText = "Противник";
            this.mkText(this._body, 500, y, 80, 11, COL_DIM).htmlText = "Боёв";
            this.mkText(this._body, 620, y, 100, 11, COL_DIM).htmlText = "Побед %";
            this.mkText(this._body, 760, y, 150, 11, COL_DIM).htmlText = "Ср. время";
            y += 16;
            var clanKeys:Array = [];
            for(var ck:String in perClan)
            {
               clanKeys.push(ck);
            }
            clanKeys.sort(function(a:String, b:String) : int
            {
               return perClan[b].b - perClan[a].b;
            });
            for(var cj:int = 0; cj < clanKeys.length; cj++)
            {
               var cKey:String = clanKeys[cj];
               var cc2:Object = perClan[cKey];
               var cwr:Number = cc2.b > 0 ? 100.0 * cc2.w / cc2.b : 0;
               var cdt:int = cc2.b > 0 ? Math.round(cc2.d / cc2.b) : 0;
               this.mkText(this._body, 14, y, 460, 12, COL_TEXT).htmlText = cKey;
               this.mkText(this._body, 500, y, 80, 12, COL_TEXT).htmlText = "" + cc2.b;
               this.mkText(this._body, 620, y, 100, 12, cwr >= 50 ? COL_POS : COL_NEG).htmlText = (Math.round(cwr * 10) / 10) + "%";
               this.mkText(this._body, 760, y, 150, 12, COL_DIM).htmlText = this.fmtDur(cdt);
               y += 18;
            }
            y += 6;

            this.mkText(this._body, 14, y, 400, 12, COL_ACC, true).htmlText = "Группировка по эло соперников";
            y += 18;
            this.mkText(this._body, 14, y, 120, 11, COL_DIM).htmlText = "Эло";
            this.mkText(this._body, 500, y, 80, 11, COL_DIM).htmlText = "Боёв";
            this.mkText(this._body, 620, y, 100, 11, COL_DIM).htmlText = "Побед %";
            this.mkText(this._body, 760, y, 150, 11, COL_DIM).htmlText = "Ср. время";
            y += 16;
            var eloKeys:Array = [];
            for(var ek:String in perElo)
            {
               eloKeys.push(ek);
            }
            eloKeys.sort(function(a:String, b:String) : int
            {
               if(a == "?")
               {
                  return 1;
               }
               if(b == "?")
               {
                  return -1;
               }
               return int(a.split("-")[0]) - int(b.split("-")[0]);
            });
            for(var ej:int = 0; ej < eloKeys.length; ej++)
            {
               var eKey:String = eloKeys[ej];
               var ee:Object = perElo[eKey];
               var ewr:Number = ee.b > 0 ? 100.0 * ee.w / ee.b : 0;
               var edt:int = ee.b > 0 ? Math.round(ee.d / ee.b) : 0;
               this.mkText(this._body, 14, y, 120, 12, COL_TEXT).htmlText = eKey;
               this.mkText(this._body, 500, y, 80, 12, COL_TEXT).htmlText = "" + ee.b;
               this.mkText(this._body, 620, y, 100, 12, ewr >= 50 ? COL_POS : COL_NEG).htmlText = (Math.round(ewr * 10) / 10) + "%";
               this.mkText(this._body, 760, y, 150, 12, COL_DIM).htmlText = this.fmtDur(edt);
               y += 18;
            }
            var totRow:TextField = this.mkText(this._body, 14, y, 460, 12, COL_ACC, true);
            totRow.htmlText = "Всего: " + totB + " боёв · " + (Math.round(1000.0 * totW / Math.max(1, totB)) / 10) + "% · ср. время " + this.fmtDur(totB > 0 ? Math.round(totD / totB) : 0);
            y += 22;
         }

         // ---- clans top (current sprint) ----
         var clansTop:Object = data.clans_top != null ? data.clans_top : [];
         this._sectionY["clans_top"] = y;"""
src = src.replace(old, new, 1)

# 5) helpers: rivalMatch + setRivalFilter (before renderSectionHeader)
old = """      private function renderSectionHeader(body:Sprite, y:int, title:String, key:String) : int"""
assert old in src, 'section header anchor'
new = """      private function rivalMatch(row:Object, data:Object, filter:String) : Boolean
      {
         if(filter == null)
         {
            return true;
         }
         var lineups:Object = data.lineups != null ? data.lineups : [];
         for(var i:int = 0; i < lineups.length; i++)
         {
            if(lineups[i].name == filter && lineups[i].members != null)
            {
               return lineups[i].members.indexOf(row.commander) >= 0;
            }
         }
         return true;
      }

      private function setRivalFilter(filter:String) : void
      {
         _rivalFilter = filter;
         if(_lastData != null)
         {
            _keepScroll = false;
            renderAll(_lastData);
         }
      }

      private function renderSectionHeader(body:Sprite, y:int, title:String, key:String) : int"""
src = src.replace(old, new, 1)

io.open(p, 'w', encoding='utf-8').write(src)
print('as3 0150 ok')
