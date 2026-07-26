"""
generate_gsi_kml.py
===================
Generates a KML file containing all GSI geochemical sample points, key villages,
and locations from the geological map to overlay in Google Earth.
"""

import os

# Estimated locations from the geological map grid
gsi_points = [
    # High Copper Zone
    {"name": "G-100 (High Cu)", "lat": 20.443056, "lon": 79.568056, "color": "blue", "desc": "GSI Sample: High Copper (69 - 87 ppm)"},
    {"name": "G-89 (High Cu)", "lat": 20.446667, "lon": 79.568056, "color": "blue", "desc": "GSI Sample: High Copper (69 - 87 ppm)"},
    {"name": "G-101 (High Cu)", "lat": 20.443056, "lon": 79.565278, "color": "blue", "desc": "GSI Sample: High Copper (69 - 87 ppm)"},
    {"name": "G-102 (High Cu)", "lat": 20.443056, "lon": 79.558333, "color": "blue", "desc": "GSI Sample: High Copper (57 - 69 ppm)"},
    {"name": "G-24 (Med-High Cu)", "lat": 20.443889, "lon": 79.551389, "color": "orange", "desc": "GSI Sample: Med-High Copper (49 - 57 ppm)"},
    {"name": "GS-7 (Med-High Cu)", "lat": 20.440278, "lon": 79.551389, "color": "orange", "desc": "GSI Sample: Med-High Copper (49 - 57 ppm)"},
    {"name": "GS-8 (Med-High Cu)", "lat": 20.434722, "lon": 79.551389, "color": "orange", "desc": "GSI Sample: Med-High Copper (49 - 57 ppm)"},
    {"name": "GS-9 (Med-High Cu)", "lat": 20.445833, "lon": 79.544444, "color": "orange", "desc": "GSI Sample: Med-High Copper (49 - 57 ppm)"},
    
    # Medium Copper Zone
    {"name": "G-32 (Med Cu)", "lat": 20.456944, "lon": 79.540278, "color": "yellow", "desc": "GSI Sample: Med Copper (42 - 49 ppm)"},
    {"name": "GS-10 (Med Cu)", "lat": 20.460278, "lon": 79.543611, "color": "yellow", "desc": "GSI Sample: Med Copper (42 - 49 ppm)"},
    
    # Low Copper Zone / Gneiss Background
    {"name": "GS-2 (Low Cu/Gneiss)", "lat": 20.480556, "lon": 79.522778, "color": "green", "desc": "GSI Sample: Low Copper (< 33 ppm)"},
    {"name": "G-311 (Low Cu/Gneiss)", "lat": 20.482000, "lon": 79.524000, "color": "green", "desc": "GSI Sample: Low Copper (< 33 ppm)"},
    {"name": "G-142 (Low Cu)", "lat": 20.444444, "lon": 79.525000, "color": "green", "desc": "GSI Sample: Low Copper (< 33 ppm)"},
    {"name": "G-143 (Low Cu)", "lat": 20.444444, "lon": 79.527778, "color": "green", "desc": "GSI Sample: Low Copper (< 33 ppm)"},
    {"name": "G-144 (Low Cu)", "lat": 20.444444, "lon": 79.533333, "color": "green", "desc": "GSI Sample: Low Copper (< 33 ppm)"},
    {"name": "G-145 (Low Cu)", "lat": 20.444444, "lon": 79.538889, "color": "green", "desc": "GSI Sample: Low Copper (< 33 ppm)"},
    
    # Key Reference Locations on the Map
    {"name": "AREGAON (Village)", "lat": 20.468056, "lon": 79.541667, "color": "purple", "desc": "Reference Village"},
    {"name": "KAJALSAR (Village)", "lat": 20.451389, "lon": 79.536111, "color": "purple", "desc": "Reference Village (GS-47)"},
    {"name": "BOTHLI (Village)", "lat": 20.475000, "lon": 79.516667, "color": "purple", "desc": "Reference Village"}
]

def main():
    kml_content = """<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
  <Document>
    <name>GSI Sample Locations &amp; References</name>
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

    for pt in gsi_points:
        style_url = f"#{pt['color']}_style"
        kml_content += f"""
    <Placemark>
      <name>{pt['name']}</name>
      <description>{pt['desc']}</description>
      <styleUrl>{style_url}</styleUrl>
      <Point>
        <coordinates>{pt['lon']},{pt['lat']},0</coordinates>
      </Point>
    </Placemark>"""

    kml_content += """
  </Document>
</kml>
"""

    # Output path
    out_path = r"C:\Users\sujal\Desktop\GEO AI\Hyperion_Index_Calculator\outputs_bothali\gsi_sample_locations.kml"
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(kml_content)
        
    print(f"KML successfully saved to: {out_path}")

if __name__ == "__main__":
    main()
