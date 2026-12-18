package me.poliroid.modsList.controls
{
   import flash.display.DisplayObject;
   import net.wg.data.constants.SoundTypes;
   import net.wg.gui.components.controls.SoundButtonEx;
   import net.wg.infrastructure.interfaces.IPopOverCaller;
   
   public class ModsListBlinkingButton extends SoundButtonEx implements IPopOverCaller
   {
      private var _blinking:Boolean = false;
      
      public function ModsListBlinkingButton()
      {
         super();
         setState("up");
      }
      
      override protected function canShowTooltipByHover() : Boolean
      {
         return enabled;
      }
      
      override protected function configUI() : void
      {
         super.configUI();
         soundType = SoundTypes.MESSANGER_BTN;
      }
      
      override protected function getStatePrefixes() : Vector.<String>
      {
         if(this._blinking)
         {
            return Vector.<String>(["blinking_",""]);
         }
         return Vector.<String>([""]);
      }
      
      public function get blinking() : Boolean
      {
         return this._blinking;
      }
      
      public function set blinking(param1:Boolean) : void
      {
         if(this.blinking == param1)
         {
            return;
         }
         this._blinking = param1;
         setState(state);
      }
      
      public function getTargetButton() : DisplayObject
      {
         return this as DisplayObject;
      }
      
      public function getHitArea() : DisplayObject
      {
         return this as DisplayObject;
      }
   }
}

