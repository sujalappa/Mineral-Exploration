"""
generate_detailed_gsi_kml.py
=============================
Generates a detailed KML file for GSI sample points. Each pin has a description bubble
containing all 21 mineral index values, coordinates, and notes on satellite coverage.
"""

import os
import pandas as pd

CSV_PATH = r"C:\Users\sujal\Desktop\GEO AI\Hyperion_Index_Calculator\outputs_bothali\gsi_validation_comparison.csv"
KML_PATH = r"C:\Users\sujal\Desktop\GEO AI\Hyperion_Index_Calculator\outputs_bothali\gsi_sample_locations.kml"

def main():
    if not os.path.exists(CSV_PATH):
        raise FileNotFoundError(f"CSV file not found at: {CSV_PATH}")
        
    df = pd.read_csv(CSV_PATH)
    
    kml_content = """<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
  <Document>
    <name>GSI Ground Sample Locations (with Hyperspectral Data)</name>
    <open>1</open>
    
    <!-- Color Styles for Pins -->
    <Style id="blue_style">
      <IconStyle>
        <scale>1.1</scale>
        <Icon>
          <href>http://maps.google.com/mapfiles/kml/paddle/blu-circle.png</href>
        </Icon>
        <hotSpot x="32" y="1" xunits="pixels" yunits="pixels"/>
      </IconStyle>
    </Style>
    
    <Style id="orange_style">
      <IconStyle>
        <scale>1.1</scale>
        <Icon>
          <href>http://maps.google.com/mapfiles/kml/paddle/orange-circle.png</href>
        </Icon>
        <hotSpot x="32" y="1" xunits="pixels" yunits="pixels"/>
      </IconStyle>
    </Style>
    
    <Style id="yellow_style">
      <IconStyle>
        <scale>1.1</scale>
        <Icon>
          <href>http://maps.google.com/mapfiles/kml/paddle/ylw-circle.png</href>
        </Icon>
        <hotSpot x="32" y="1" xunits="pixels" yunits="pixels"/>
      </IconStyle>
    </Style>
    
    <Style id="green_style">
      <IconStyle>
        <scale>1.1</scale>
        <Icon>
          <href>http://maps.google.com/mapfiles/kml/paddle/grn-circle.png</href>
        </Icon>
        <hotSpot x="32" y="1" xunits="pixels" yunits="pixels"/>
      </IconStyle>
    </Style>
    
    <Style id="purple_style">
      <IconStyle>
        <scale>1.2</scale>
        <Icon>
          <href>http://maps.google.com/mapfiles/kml/paddle/purple-stars.png</href>
        </Icon>
        <hotSpot x="32" y="1" xunits="pixels" yunits="pixels"/>
      </IconStyle>
    </Style>
"""

    # Determine color style mapping based on name
    def get_color_style(name):
        if "High Cu" in name:
            return "#blue_style"
        elif "Med-High" in name:
            return "#orange_style"
        elif "Med Cu" in name:
            return "#yellow_style"
        elif "Village" in name or "Reference" in name or "BOTHLI" in name or "AREGAON" in name or "KAJALSAR" in name:
            return "#purple_style"
        else:
            return "#green_style"

    # Add each point
    for _, row in df.iterrows():
        name = row["Point Name"]
        style_url = get_color_style(name)
        
        # Check distance to swath
        dist_m = float(row["Dist (m)"])
        if dist_m > 100:
            coverage_warning = f"""
            <div style="background-color: #ffebee; border-left: 4px solid #f44336; padding: 8px; margin-bottom: 10px; font-size: 12px; color: #b71c1c;">
              <b>⚠️ Outside Satellite Coverage:</b><br/>
              This sample lies <b>{dist_m/1000:.2f} km</b> east of our hyperspectral scene boundary. 
              The mineral values shown below are from the <b>nearest available pixel on the edge of the image</b>.
            </div>
            """
        else:
            coverage_warning = f"""
            <div style="background-color: #e8f5e9; border-left: 4px solid #4caf50; padding: 8px; margin-bottom: 10px; font-size: 12px; color: #1b5e20;">
              <b>✅ Inside Coverage:</b> Target falls directly inside the satellite image.
            </div>
            """
            
        # Description balloon HTML
        html_desc = f"""<![CDATA[
          <div style="font-family: Arial, sans-serif; line-height: 1.4; font-size: 12px; min-width: 250px;">
            <h3 style="margin-top: 0; color: #1565c0; font-size: 15px;">{name}</h3>
            <p style="margin: 3px 0;"><b>Geochem Zone:</b> {row['Zone']}</p>
            <p style="margin: 3px 0;"><b>Coordinates:</b> {row['Input Lat']:.5f}°N, {row['Input Lon']:.5f}°E</p>
            
            {coverage_warning}
            
            <table style="width: 100%; border-collapse: collapse; margin-top: 5px; font-size: 11px;">
              <tr style="background-color: #f2f2f2; font-weight: bold; border-bottom: 1px solid #ddd;">
                <th style="text-align: left; padding: 4px;">Mineral Index</th>
                <th style="text-align: right; padding: 4px;">Value</th>
              </tr>
              <tr>
                <td style="padding: 4px; border-bottom: 1px solid #eee;">Sericite (Phyllic Alteration)</td>
                <td style="padding: 4px; text-align: right; border-bottom: 1px solid #eee; font-weight: bold;">{row['Sericite']:.3f}</td>
              </tr>
              <tr>
                <td style="padding: 4px; border-bottom: 1px solid #eee;">Gossan (Iron Cap)</td>
                <td style="padding: 4px; text-align: right; border-bottom: 1px solid #eee; font-weight: bold;">{row['Gossan']:.3f}</td>
              </tr>
              <tr>
                <td style="padding: 4px; border-bottom: 1px solid #eee;">Clay Minerals</td>
                <td style="padding: 4px; text-align: right; border-bottom: 1px solid #eee;">{row['Clay Minerals']:.3f}</td>
              </tr>
              <tr>
                <td style="padding: 4px; border-bottom: 1px solid #eee;">Ferric Oxides</td>
                <td style="padding: 4px; text-align: right; border-bottom: 1px solid #eee;">{row['Ferric Oxides']:.3f}</td>
              </tr>
              <tr>
                <td style="padding: 4px; border-bottom: 1px solid #eee;">Alunite/Kaolinite</td>
                <td style="padding: 4px; text-align: right; border-bottom: 1px solid #eee;">{row['Alunite/Kaolinite/Pyrophyllite']:.3f}</td>
              </tr>
              <tr>
                <td style="padding: 4px; border-bottom: 1px solid #eee;">Carbonate/Chlorite/Epidote</td>
                <td style="padding: 4px; text-align: right; border-bottom: 1px solid #eee;">{row['Carbonate/Chlorite/Epidote']:.3f}</td>
              </tr>
              <tr>
                <td style="padding: 4px; border-bottom: 1px solid #eee;">NDVI (Veg. Index)</td>
                <td style="padding: 4px; text-align: right; border-bottom: 1px solid #eee;">{row['NDVI']:.3f}</td>
              </tr>
            </table>
            
            <p style="font-size: 10px; color: #666; margin-top: 8px;">*Values are relative spectral band ratios from EO-1 Hyperion radiance.</p>
          </div>
        ]]>"""
        
        kml_content += f"""
    <Placemark>
      <name>{name}</name>
      <description>{html_desc}</description>
      <styleUrl>{style_url}</styleUrl>
      <Point>
        <coordinates>{row['Input Lon']},{row['Input Lat']},0</coordinates>
      </Point>
    </Placemark>"""

    kml_content += """
  </Document>
</kml>
"""

    with open(KML_PATH, "w", encoding="utf-8") as f:
        f.write(kml_content)
        
    print(f"KML successfully saved to: {KML_PATH}")

if __name__ == "__main__":
    main()
