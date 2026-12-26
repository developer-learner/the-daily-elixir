const SVG_NS = "http://www.w3.org/2000/svg";

function createSvgElement(tag, attributes = {}) {
  const element = document.createElementNS(SVG_NS, tag);
  for (const [name, value] of Object.entries(attributes)) {
    element.setAttribute(name, String(value));
  }
  return element;
}

function appendLine(parent, x1, y1, x2, y2, strokeWidth) {
  parent.appendChild(createSvgElement("line", {
    x1,
    y1,
    x2,
    y2,
    stroke: "var(--ink)",
    "stroke-width": strokeWidth
  }));
}

function appendSky(svg) {
  for (let index = 0; index < 15; index += 1) {
    const strokeWidth = 1.9 - index * (1.4 / 14);
    appendLine(svg, 0, 14 + index * 17, 1200, 14 + index * 17, strokeWidth);
  }
}

function appendMoon(svg) {
  svg.appendChild(createSvgElement("circle", {
    cx: 1080,
    cy: 58,
    r: 30,
    fill: "var(--paper)",
    stroke: "var(--ink)",
    "stroke-width": 2
  }));
}

function getBuildingOrder(count) {
  const order = [];
  const middle = Math.floor(count / 2);

  for (let index = 0; index < count; index += 1) {
    let slotIndex;
    if (index % 2 === 0) {
      slotIndex = middle + index / 2;
    } else {
      slotIndex = middle - (index + 1) / 2;
    }
    order.push({ buildingIndex: index, slotIndex });
  }

  return order;
}

function getNameLines(name) {
  if (name.length <= 12 || !name.includes(" ")) {
    return [name];
  }

  const spaces = [];
  for (let index = 0; index < name.length; index += 1) {
    if (name[index] === " ") {
      spaces.push(index);
    }
  }

  let bestSplit = null;
  let bestLongestLine = Infinity;

  for (const split of spaces) {
    const firstLength = split;
    const secondLength = name.length - split - 1;
    const longestLine = Math.max(firstLength, secondLength);

    if (longestLine < bestLongestLine) {
      bestLongestLine = longestLine;
      bestSplit = split;
    }
  }

  return [
    name.slice(0, bestSplit),
    name.slice(bestSplit + 1)
  ];
}

function appendName(group, name, centerX, scale) {
  const text = createSvgElement("text", {
    "data-testid": "building-name",
    x: centerX,
    y: 286 * scale,
    fill: "var(--ink)",
    "font-size": 15 * scale,
    "text-anchor": "middle"
  });

  const lines = getNameLines(name);
  lines.forEach((line, index) => {
    const tspan = createSvgElement("tspan", {
      x: centerX,
      dy: index === 0 ? 0 : 17 * scale
    });
    tspan.textContent = line;
    text.appendChild(tspan);
  });

  group.appendChild(text);
}

function appendRoof(group, name, wallX, wallY, wallWidth, scale) {
  const roofType = [...name].reduce((sum, character) => sum + character.charCodeAt(0), 0) % 4;

  if (roofType === 0) {
    group.appendChild(createSvgElement("rect", {
      x: wallX - 6 * scale,
      y: wallY - 10 * scale,
      width: wallWidth + 12 * scale,
      height: 10 * scale,
      fill: "var(--ink)"
    }));
    return;
  }

  if (roofType === 1) {
    group.appendChild(createSvgElement("polygon", {
      points: `${wallX},${wallY} ${wallX + wallWidth / 2},${wallY - 26 * scale} ${wallX + wallWidth},${wallY}`,
      fill: "var(--ink)"
    }));
    return;
  }

  if (roofType === 2) {
    group.appendChild(createSvgElement("path", {
      d: `M ${wallX} ${wallY} A ${wallWidth / 2} ${wallWidth / 2} 0 0 1 ${wallX + wallWidth} ${wallY} Z`,
      fill: "var(--ink)"
    }));
    return;
  }

  group.appendChild(createSvgElement("rect", {
    x: wallX + wallWidth * 0.68,
    y: wallY - 24 * scale,
    width: 18 * scale,
    height: 24 * scale,
    fill: "var(--ink)"
  }));
}

function appendWindows(group, hours, wallX, wallY, wallWidth, wallHeight, scale) {
  const litHours = new Set(hours);
  const gapX = 6 * scale;
  const gapY = 6 * scale;
  const windowWidth = (wallWidth - gapX * 5) / 4;
  const windowHeight = (wallHeight - gapY * 7) / 6;

  for (let index = 0; index < 24; index += 1) {
    const column = index % 4;
    const row = Math.floor(index / 4);
    const isLit = litHours.has(index);
    const attributes = {
      "data-testid": "window",
      "data-lit": isLit ? "true" : "false",
      x: wallX + gapX + column * (windowWidth + gapX),
      y: wallY + gapY + row * (windowHeight + gapY),
      width: windowWidth,
      height: windowHeight,
      "stroke-width": scale
    };

    if (isLit) {
      attributes.fill = "var(--lamp)";
      attributes.stroke = "var(--lamp)";
    } else {
      attributes.fill = "none";
      attributes.stroke = "var(--paper)";
      attributes.opacity = 0.35;
    }

    group.appendChild(createSvgElement("rect", attributes));
  }
}

function appendBuilding(svg, building, slotIndex, slotWidth, count, mostChanges, scale) {
  const rowStart = (1200 - count * slotWidth) / 2;
  const centerX = (rowStart + (slotIndex + 0.5) * slotWidth) * scale;
  const wallWidth = Math.min(slotWidth * 0.74, 120) * scale;
  const wallHeight = (84 + 150 * Math.sqrt(building.changes / mostChanges)) * scale;
  const wallX = centerX - wallWidth / 2;
  const wallY = 262 * scale - wallHeight;
  const group = createSvgElement("g", { "data-testid": "building" });

  group.appendChild(createSvgElement("rect", {
    x: wallX - 5 * scale,
    y: wallY - 4 * scale,
    width: wallWidth + 10 * scale,
    height: wallHeight + 4 * scale,
    fill: "var(--paper)"
  }));

  group.appendChild(createSvgElement("rect", {
    "data-testid": "wall",
    x: wallX,
    y: wallY,
    width: wallWidth,
    height: wallHeight,
    fill: "var(--ink)"
  }));

  appendRoof(group, building.name, wallX, wallY, wallWidth, scale);
  appendWindows(group, building.hours, wallX, wallY, wallWidth, wallHeight, scale);
  appendName(group, building.name, centerX, scale);
  svg.appendChild(group);
}

export function drawSkyline(buildings) {
  const svg = createSvgElement("svg", {
    viewBox: "0 0 1200 310",
    role: "img",
    "aria-label": "Newspaper skyline of local buildings and their opening hours"
  });

  appendSky(svg);
  appendMoon(svg);

  const count = buildings.length;
  if (count > 0) {
    const scale = 1;
    const slotCount = Math.max(count, 6);
    const slotWidth = 1200 / slotCount;
    const mostChanges = Math.max(...buildings.map((building) => building.changes));

    for (const { buildingIndex, slotIndex } of getBuildingOrder(count)) {
      appendBuilding(svg, buildings[buildingIndex], slotIndex, slotWidth, count, mostChanges, scale);
    }
  }

  const street = createSvgElement("line", {
    x1: 0,
    y1: 262,
    x2: 1200,
    y2: 262,
    stroke: "var(--ink)",
    "stroke-width": 3,
    "data-testid": "street"
  });
  svg.appendChild(street);

  return svg;
}