package me.poliroid.modsList.controls
{
   import flash.events.MouseEvent;
   import flash.text.TextField;
   import me.poliroid.modsList.data.ModsListItemRendererVO;
   import net.wg.gui.components.assets.NewIndicator;
   import net.wg.gui.components.controls.Image;
   import net.wg.gui.components.controls.SoundListItemRenderer;
   import org.idmedia.as3commons.util.StringUtils;
   import scaleform.clik.constants.InvalidationType;
   
   public class ModsListItemRenderer extends SoundListItemRenderer
   {
      public var alertMC:NewIndicator = null;
      
      public var modIcon:Image = null;
      
      public var modNameTF:TextField = null;
      
      private var model:ModsListItemRendererVO = null;
      
      public function ModsListItemRenderer()
      {
         super();
         mouseEnabledOnDisabled = false;
      }
      
      override protected function handleMouseRollOver(param1:MouseEvent) : void
      {
         super.handleMouseRollOver(param1);
         if(StringUtils.isNotEmpty(this.model.descriptionLabel))
         {
            App.toolTipMgr.showComplex(this.model.descriptionLabel);
         }
      }
      
      override protected function handleMouseRollOut(param1:MouseEvent) : void
      {
         super.handleMouseRollOut(param1);
         App.toolTipMgr.hide();
      }
      
      override public function setData(param1:Object) : void
      {
         if(param1 == null)
         {
            return;
         }
         super.setData(param1);
         this.model = ModsListItemRendererVO(param1);
         invalidateSize();
      }
      
      override protected function onDispose() : void
      {
         if(this.alertMC)
         {
            this.alertMC.dispose();
         }
         if(this.modIcon)
         {
            this.modIcon.dispose();
         }
         this.modNameTF = null;
         this.alertMC = null;
         this.modIcon = null;
         this.model = null;
         super.onDispose();
      }
      
      override protected function draw() : void
      {
         super.draw();
         if(this.model == null)
         {
            return;
         }
         if(isInvalid(InvalidationType.SIZE))
         {
            enabled = this.model.isEnabled;
            if(!this.model.isEnabled)
            {
               gotoAndPlay("disabled");
            }
            this.modNameTF.text = this.model.nameLabel;
            if(StringUtils.isNotEmpty(this.model.icon))
            {
               this.modIcon.source = this.model.icon;
            }
            this.alertMC.visible = this.model.isAlerting;
         }
      }
   }
}

