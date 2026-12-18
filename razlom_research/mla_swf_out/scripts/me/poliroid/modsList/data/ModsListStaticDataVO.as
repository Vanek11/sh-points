package me.poliroid.modsList.data
{
   import net.wg.data.daapi.base.DAAPIDataClass;
   
   public class ModsListStaticDataVO extends DAAPIDataClass
   {
      public var buttonLinkage:String = "";
      
      public var titleLabel:String = "";
      
      public var descriptionLabel:String = "";
      
      public var closeButtonVisible:Boolean = false;
      
      public function ModsListStaticDataVO(param1:Object)
      {
         super(param1);
      }
   }
}

