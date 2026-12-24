import "./globals.css";
import type {ReactNode} from "react";
import {themeScript} from "./ui/theme-bootstrap";
export const metadata={title:"stratum | Enterprise knowledge intelligence",description:"Enterprise knowledge, grounded in evidence."};
export default function RootLayout({children}:{children:ReactNode}){
 return <html lang="en" suppressHydrationWarning><head><script dangerouslySetInnerHTML={{__html:themeScript}}/></head><body>{children}</body></html>;
}
