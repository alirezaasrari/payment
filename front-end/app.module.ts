// app.module.ts
import { NgModule } from '@angular/core';
import { BrowserModule } from '@angular/platform-browser';
import { HttpClientModule } from '@angular/common/http'; // Import this
import { FormsModule } from '@angular/forms'; // For ngModel

import { AppComponent } from './app.component';
// ... other imports

@NgModule({
  declarations: [
    AppComponent,
    // ... your components
  ],
  imports: [
    BrowserModule,
    HttpClientModule, // Add this
    FormsModule,      // Add this for forms
    // ... other modules
  ],
  providers: [],
  bootstrap: [AppComponent]
})
export class AppModule { }
