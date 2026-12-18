package
{
   import adobe.utils.*;
   import flash.accessibility.*;
   import flash.desktop.*;
   import flash.display.*;
   import flash.errors.*;
   import flash.events.*;
   import flash.external.*;
   import flash.filters.*;
   import flash.geom.*;
   import flash.globalization.*;
   import flash.media.*;
   import flash.net.*;
   import flash.net.drm.*;
   import flash.printing.*;
   import flash.profiler.*;
   import flash.sampler.*;
   import flash.sensors.*;
   import flash.system.*;
   import flash.text.*;
   import flash.text.engine.*;
   import flash.text.ime.*;
   import flash.ui.*;
   import flash.utils.*;
   import flash.xml.*;
   import me.poliroid.modsList.ModsListPopover;
   
   [Embed(source="/_assets/assets.swf", symbol="symbol10")]
   public dynamic class ModsListPopoverUI extends ModsListPopover
   {
      public function ModsListPopoverUI()
      {
         super();
         this.__setProp_modsList_ModsListPopoverUI_modsList_0();
         this.__setProp_scrollBar_ModsListPopoverUI_modsList_0();
      }
      
      internal function __setProp_modsList_ModsListPopoverUI_modsList_0() : *
      {
         try
         {
            modsList["componentInspectorSetting"] = true;
         }
         catch(e:Error)
         {
         }
         modsList.itemRendererName = "ModsListItemRendererUI";
         modsList.scrollBar = "scrollBar";
         modsList.width = 280;
         modsList.wrapping = "normal";
         try
         {
            modsList["componentInspectorSetting"] = false;
         }
         catch(e:Error)
         {
         }
      }
      
      internal function __setProp_scrollBar_ModsListPopoverUI_modsList_0() : *
      {
         try
         {
            scrollBar["componentInspectorSetting"] = true;
         }
         catch(e:Error)
         {
         }
         scrollBar.height = 595;
         try
         {
            scrollBar["componentInspectorSetting"] = false;
         }
         catch(e:Error)
         {
         }
      }
   }
}

