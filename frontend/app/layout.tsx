import "./globals.css";
import type { ReactNode } from "react";
export const metadata = {title:"Stratum | Knowledge workspace",description:"Enterprise document intelligence"};
export default function RootLayout({children}:{children:ReactNode}) {
  return <html lang="en"><body>{children}</body></html>;
}
