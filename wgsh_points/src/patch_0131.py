# -*- coding: utf-8 -*-
# patch_0131.py - combat until fix, sprint tab closure fix, labels, tab shift
import io

p = r'C:\Users\ПК\Desktop\Project\Ratte\wgsh_points\src\mod_wgsh_points.py'
src = io.open(p, encoding='utf-8').read()

# 1) combatPages: use until for sprint windows
old = """    def combatPages(self, done):
        state = {'offset': 0, 'limit': 100, 'pages': 0, 'maxPages': 20}
        sprintStart = int(self.sprint.get('sprint_start_date') or 0)
        if not sprintStart:
            done(None)
            return

        def page():
            path = '/wgshevents/clan/combat_log?offset=%d&limit=%d&tzone=3' % (state['offset'], state['limit'])"""
assert old in src, 'combatPages'
new = """    def combatPages(self, done):
        state = {'offset': 0, 'limit': 100, 'pages': 0, 'maxPages': 20}
        sprintStart = int(self.sprint.get('sprint_start_date') or 0)
        if not sprintStart:
            done(None)
            return
        combatUntil = getattr(self, 'combatUntil', None)

        def page():
            path = '/wgshevents/clan/combat_log?offset=%d&limit=%d&tzone=3' % (state['offset'], state['limit'])
            if combatUntil is not None:
                path += '&until=%d' % int(combatUntil)"""
src = src.replace(old, new, 1)

# 2) sprint flow sets combatUntil
old = """    loader.sprint = {'sprint_start_date': win['sprint_start_date'],
                     'sprint_end_date': win['sprint_end_date'],
                     'sprint_number': number,
                     'sprint_type': _CURRENT_SPRINT.get('type')}"""
assert old in src, 'flow sprint'
new = """    loader.sprint = {'sprint_start_date': win['sprint_start_date'],
                     'sprint_end_date': win['sprint_end_date'],
                     'sprint_number': number,
                     'sprint_type': _CURRENT_SPRINT.get('type')}
    loader.combatUntil = win['sprint_end_date'] + 120"""
src = src.replace(old, new, 1)

io.open(p, 'w', encoding='utf-8').write(src)
print('python 0131 ok')

# ================= AS3 =================
p = r'C:\Users\ПК\Desktop\Project\Ratte\wgsh_points\swf\src\SHPointsPanel.as'
src = io.open(p, encoding='utf-8').read()

# 3) sprint tab click: factory (no hoisted closure)
old = """            var t:TextField = this.mkText(btn, 0, 2, 64, 11, active ? 0xFFFFFF : 0xBFE3FF, active);
            t.htmlText = "<p align=\\'center\\'>" + tab.label + "</p>";
            btn.addEventListener(MouseEvent.CLICK, function(e:MouseEvent) : void
            {
               if(onSelectSprint != null)
               {
                  onSelectSprint(num);
               }
            });
            this._sprintTabs.addChild(btn);"""
assert old in src, 'sprint tab click'
new = """            var t:TextField = this.mkText(btn, 0, 2, 64, 11, active ? 0xFFFFFF : 0xBFE3FF, active);
            t.htmlText = "<p align=\\'center\\'>" + tab.label + "</p>";
            btn.addEventListener(MouseEvent.CLICK, this.makeSprintTabHandler(num));
            this._sprintTabs.addChild(btn);"""
src = src.replace(old, new, 1)

# 4) factory method (before renderSprintTabs)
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

# 5) short tab labels (first token only)
old = """            var t:TextField = this.mkText(btn, 0, 2, 64, 11, active ? 0xFFFFFF : 0xBFE3FF, active);
            t.htmlText = "<p align=\\'center\\'>" + tab.label + "</p>";"""
assert old in src, 'tab label'
new = """            var t:TextField = this.mkText(btn, 0, 2, 64, 11, active ? 0xFFFFFF : 0xBFE3FF, active);
            var shortLabel:String = String(tab.label).split(" ")[0];
            t.htmlText = "<p align=\\'center\\'>" + shortLabel + "</p>";"""
src = src.replace(old, new, 1)

# 6) shift section tabs right (sprint tabs occupy 0-204)
old = """         this.mkButton(this._tabs, 180, 4, 108, 18, "Составы", function() : void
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
assert old in src, 'section tabs'
new = """         this.mkButton(this._tabs, 214, 4, 108, 18, "Составы", function() : void
         {
            gotoSection("lineups");
         });
         this.mkButton(this._tabs, 328, 4, 96, 18, "Матрица", function() : void
         {
            gotoSection("matrix");
         });
         this.mkButton(this._tabs, 430, 4, 96, 18, "Игроки", function() : void
         {
            gotoSection("players");
         });
         this.mkButton(this._tabs, 532, 4, 96, 18, "Бои", function() : void
         {
            gotoSection("battles");
         });
         this.mkButton(this._tabs, 634, 4, 96, 18, "Кланы", function() : void
         {
            gotoSection("clans_top");
         });
         this.mkButton(this._tabs, 736, 4, 84, 18, "Сезон", function() : void
         {
            gotoSection("season");
         });
         this.mkButton(this._tabs, 826, 4, 84, 18, "Клан", function() : void
         {
            gotoSection("clan");
         });"""
src = src.replace(old, new, 1)

io.open(p, 'w', encoding='utf-8').write(src)
print('as3 0131 ok')
