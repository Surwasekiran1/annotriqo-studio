"use strict";
(() => {
 const names=["midnight","daybreak","orchid"];
 let theme="midnight";
 try{const saved=localStorage.getItem("annotriqo-theme");if(names.includes(saved))theme=saved;}catch{}
 document.documentElement.dataset.theme=theme;
 document.addEventListener("DOMContentLoaded",()=>{
  const picker=document.getElementById("theme-choice");
  if(!picker)return;
  picker.value=theme;
  picker.addEventListener("change",()=>{
   if(!names.includes(picker.value))return;
   document.documentElement.dataset.theme=picker.value;
   try{localStorage.setItem("annotriqo-theme",picker.value);}catch{}
  });
 });
})();
